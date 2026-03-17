"""
This module defines the set of tools available to the AI agent (Xaya).
Each function is decorated with @tool, allowing the LangChain-based models
to understand the function's purpose and required parameters via its Docstring.
"""

import os
from langchain_core.tools import tool
from backend_utils import get_dynamodb_resource, clean_decimal, format_db_error

# Initialize shared database tables
dynamodb = get_dynamodb_resource()
orders_table = dynamodb.Table('Orders')
policies_table = dynamodb.Table('SupportPolicies')
tickets_table = dynamodb.Table('SupportTickets')

@tool
def update_shipping_address(order_id: str, new_address: str):
    """
    Updates the shipping address for a specific order in DynamoDB.
    Validates that the order exists and is still in 'PENDING' status.
    """
    try:
        response = orders_table.get_item(Key={'order_id': order_id})
        if 'Item' not in response:
            return "Update failed: Order not found in our records."
            
        item = response['Item']
        if item.get('status') == 'PENDING':
            orders_table.update_item(
                Key={'order_id': order_id},
                UpdateExpression="set shipping_address = :a",
                ExpressionAttributeValues={':a': new_address}
            )
            return f"Shipping address for Order {order_id} has been successfully updated to: {new_address}."
        
        return f"Update failed: Order status is '{item.get('status')}'. Address changes can only be made while pending."
    except Exception as e:
        return format_db_error(e)

@tool
def cancel_order(order_id: str):
    """
    Cancels an existing order if it is in 'PENDING' status.
    This action is final and cannot be undone.
    """
    try:
        response = orders_table.get_item(Key={'order_id': order_id})
        if 'Item' not in response:
            return "Cancellation failed: No order found with that ID."
            
        status = response['Item'].get('status')
        if status == 'PENDING':
            orders_table.update_item(
                Key={'order_id': order_id},
                UpdateExpression="set #s = :c",
                ExpressionAttributeNames={'#s': 'status'},
                ExpressionAttributeValues={':c': 'CANCELLED'}
            )
            return f"Order {order_id} has been successfully cancelled and will not be shipped."
        
        return f"Cancellation failed: Order is already '{status}' and cannot be stopped."
    except Exception as e:
        return format_db_error(e)

@tool
def create_return_request(order_id: str, reason: str):
    """
    Initiates a return process for an order that has already been 'DELIVERED'.
    Requires a valid reason for the return.
    """
    try:
        response = orders_table.get_item(Key={'order_id': order_id})
        if 'Item' not in response:
            return "Return request failed: Order not found."
            
        status = response['Item'].get('status')
        if status == 'DELIVERED':
            orders_table.update_item(
                Key={'order_id': order_id},
                UpdateExpression="set #s = :r, return_reason = :rr",
                ExpressionAttributeNames={'#s': 'status'},
                ExpressionAttributeValues={':r': 'RETURN_REQUESTED', ':rr': reason}
            )
            return f"Return request for Order {order_id} has been logged. Reason: '{reason}'. A return label will be sent to your email."
        
        return f"Return request failed: Cannot return an order that is currently '{status}'."
    except Exception as e:
        return format_db_error(e)

@tool
def check_refund_status(order_id: str):
    """
    Retrieves the current refund status for an order.
    Typically used after an item has been marked as 'RETURNED'.
    """
    try:
        response = orders_table.get_item(Key={'order_id': order_id})
        if 'Item' not in response:
            return "Status check failed: Order not found."
            
        item = response['Item']
        if item.get('status') == 'RETURNED':
            refund_status = item.get('refund_status', 'Processing: Expect refund within 5 business days.')
            return f"Refund Status for Order {order_id}: {refund_status}."
        
        return f"Refund information is not yet available as the order status is currently '{item.get('status')}'."
    except Exception as e:
        return format_db_error(e)

@tool
def track_order(order_id: str):
    """
    Returns high-level tracking information, status, and carrier details for an order.
    """
    try:
        response = orders_table.get_item(Key={'order_id': order_id})
        if 'Item' not in response:
            return "Tracking failed: Order not found."
            
        item = response['Item']
        status = item.get('status', 'PENDING')
        
        if status == 'SHIPPED':
            tracking_number = item.get('tracking_number', 'PENDING_ASSIGNMENT')
            return f"Order {order_id} is in transit. Your tracking number is {tracking_number}."
        
        if status == 'DELIVERED':
            return f"Order {order_id} was delivered on {item.get('delivered_date', 'recently')}."
            
        return f"Order {order_id} is currently in the '{status}' state. It has not yet been handed to the carrier."
    except Exception as e:
        return format_db_error(e)

@tool
def get_order_details(order_id: str):
    """
    Fetches the complete granular details of an order, including all items, 
    individual prices, total amount, and shipping destination.
    """
    try:
        response = orders_table.get_item(Key={'order_id': order_id})
        if 'Item' not in response:
            return "No order details found for that ID."
            
        item = response['Item']
        # Use centralized helper for Decimal conversion
        return clean_decimal({
            "order_id": item.get("order_id"),
            "status": item.get("status"),
            "customer": item.get("customer_name"),
            "items": item.get("items", []),
            "total": item.get("total", 0),
            "address": item.get("shipping_address"),
            "date": item.get("order_date"),
            "estimated_delivery": item.get("estimated_delivery")
        })
    except Exception as e:
        return format_db_error(e)

@tool
def get_support_policy(category: str):
    """
    Returns specific company policies for categories like 'Returns', 'Shipping', or 'Refunds'.
    Use this to answer procedural questions about how the store operates.
    """
    try:
        response = policies_table.get_item(Key={'category': category})
        
        if 'Item' in response:
            return response['Item'].get('text', "Details found, but the policy text is empty.")
        
        # Fallback to general policy
        gen_response = policies_table.get_item(Key={'category': 'General'})
        gen_text = gen_response['Item'].get('text', "Our standard customer support guidelines apply.") if 'Item' in gen_response else "No policy found."
        
        return f"I don't have a specific policy for '{category}'. However, our general policy states: {gen_text}"
    except Exception as e:
        return f"Policy lookup error: {str(e)}"

@tool
def create_support_ticket(user_id: str, order_id: str, description: str):
    """
    Escalates an issue by creating a support ticket in our internal system.
    Returns a Ticket ID (e.g., TKT-XXXXX) for the user to reference.
    """
    try:
        import uuid
        import time
        
        ticket_id = f"TKT-{uuid.uuid4().hex[:8].upper()}"
        tickets_table.put_item(Item={
            'ticket_id': ticket_id,
            'user_id': user_id,
            'order_id': order_id,
            'description': description,
            'status': 'OPEN',
            'created_at': time.strftime('%Y-%m-%d %H:%M:%S')
        })
        
        return f"Support ticket created successfully. Reference ID: {ticket_id}. Our team will review your request for Order {order_id}."
    except Exception as e:
        return f"Ticket creation failed: {str(e)}"

@tool
def list_user_orders(user_id: str):
    """
    Returns a summary list of all orders associated with a user ID.
    Used for general 'where are my orders?' inquiries.
    """
    try:
        from boto3.dynamodb.conditions import Attr
        # FIX: Corrected the scan result iteration
        response = orders_table.scan(FilterExpression=Attr('user_id').eq(user_id))
        items = response.get('Items', [])

        summaries = []
        for item in items:
            summaries.append({
                "order_id": item.get("order_id"),
                "date": item.get("order_date"),
                "status": item.get("status"),
                "total": clean_decimal(item.get("total", 0))
            })
        
        # Return most recent orders first
        return sorted(summaries, key=lambda x: x['date'], reverse=True)
    except Exception as e:
        return format_db_error(e)
