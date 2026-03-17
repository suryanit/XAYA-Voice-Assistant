import boto3
import os
from decimal import Decimal

# Connect to DynamoDB using the default session
dynamodb = boto3.resource('dynamodb', region_name=os.getenv('AWS_DEFAULT_REGION', 'us-east-1'))

def setup_database():
    table_name = 'Orders'
    
    # Check if table exists
    existing_tables = list(dynamodb.meta.client.list_tables()['TableNames'])
    
    # Create Orders table
    if table_name not in existing_tables:
        print(f"Creating table '{table_name}'...")
        table = dynamodb.create_table(
            TableName=table_name,
            KeySchema=[{'AttributeName': 'order_id', 'KeyType': 'HASH'}],
            AttributeDefinitions=[{'AttributeName': 'order_id', 'AttributeType': 'S'}],
            BillingMode='PAY_PER_REQUEST'
        )
        table.meta.client.get_waiter('table_exists').wait(TableName=table_name)
        print("Table created successfully!")
    else:
        print(f"Table '{table_name}' already exists.")
        table = dynamodb.Table(table_name)


    # Create SupportTickets table
    tickets_table_name = 'SupportTickets'
    if tickets_table_name not in existing_tables:
        print(f"Creating table '{tickets_table_name}'...")
        table = dynamodb.create_table(
            TableName=tickets_table_name,
            KeySchema=[{'AttributeName': 'ticket_id', 'KeyType': 'HASH'}],
            AttributeDefinitions=[{'AttributeName': 'ticket_id', 'AttributeType': 'S'}],
            BillingMode='PAY_PER_REQUEST'
        )
        table.meta.client.get_waiter('table_exists').wait(TableName=tickets_table_name)
        print("Table created successfully!")
    else:
        print(f"Table '{tickets_table_name}' already exists.")

    # Create SupportPolicies table
    policies_table_name = 'SupportPolicies'
    if policies_table_name not in existing_tables:
        print(f"Creating table '{policies_table_name}'...")
        table = dynamodb.create_table(
            TableName=policies_table_name,
            KeySchema=[{'AttributeName': 'category', 'KeyType': 'HASH'}],
            AttributeDefinitions=[{'AttributeName': 'category', 'AttributeType': 'S'}],
            BillingMode='PAY_PER_REQUEST'
        )
        table.meta.client.get_waiter('table_exists').wait(TableName=policies_table_name)
        print("Table created successfully!")
    else:
        print(f"Table '{policies_table_name}' already exists.")

    # ── CLEAR TABLES BEFORE SEEDING ──
    def clear_table(name, key_name):
        print(f"Clearing table '{name}'...")
        table = dynamodb.Table(name)
        scan = table.scan()
        with table.batch_writer() as batch:
            for each in scan['Items']:
                batch.delete_item(Key={key_name: each[key_name]})
        print(f"Table '{name}' cleared.")

    clear_table('Orders', 'order_id')
    clear_table('SupportTickets', 'ticket_id')
    clear_table('SupportPolicies', 'category')


    # Seed SupportPolicies
    print("Seeding support policies...")
    policies_table = dynamodb.Table(policies_table_name)
    initial_policies = [
        {"category": "Returns", "text": "You can return items within 30 days of delivery. Items must be in original packaging."},
        {"category": "Shipping", "text": "Standard shipping takes 3-5 business days. Express takes 1-2 days."},
        {"category": "Refunds", "text": "Refunds are processed to the original payment method within 5-7 business days of receiving the return."},
        {"category": "General", "text": "Xaya is available 24/7 for automated support in the AYA Store. Human agents are online 9am-5pm EST."}
    ]
    with policies_table.batch_writer() as batch:
        for p in initial_policies:
            batch.put_item(Item=p)
    print("Support policies seeded!")

    # Seed with enriched dummy data

    print("Seeding enriched dummy data...")
    dummy_orders = [
        {
            'order_id': '101',
            'user_id': 'test_user',
            'customer_name': 'Test User',
            'status': 'PENDING',
            'shipping_address': '525 N Lamar Blvd, Austin, TX 78703',
            'order_date': '2026-03-10',
            'estimated_delivery': '2026-03-18',
            'items': [
                {'name': 'Wireless Noise-Cancelling Headphones', 'price': Decimal('149.99'), 'qty': 1},
                {'name': 'USB-C Charging Cable (6ft)', 'price': Decimal('12.99'), 'qty': 2}
            ],
            'total': Decimal('175.97')
        },
        {
            'order_id': '102',
            'user_id': 'test_user',
            'customer_name': 'Test User',
            'status': 'PROCESSING',
            'shipping_address': '2000 E 6th St, Austin, TX 78702',
            'order_date': '2026-03-12',
            'estimated_delivery': '2026-03-20',
            'items': [
                {'name': 'Mechanical Keyboard (Cherry MX Blue)', 'price': Decimal('89.99'), 'qty': 1},
                {'name': 'Ergonomic Mouse Pad', 'price': Decimal('24.99'), 'qty': 1}
            ],
            'total': Decimal('114.98')
        },
        {
            'order_id': '103',
            'user_id': 'test_user',
            'customer_name': 'Test User',
            'status': 'SHIPPED',
            'shipping_address': '3200 N Lamar Blvd, Austin, TX 78705',
            'order_date': '2026-03-11',
            'estimated_delivery': '2026-03-15',
            'tracking_number': 'UPS_1234567890',
            'items': [
                {'name': '4K Webcam with Mic', 'price': Decimal('79.99'), 'qty': 1}
            ],
            'total': Decimal('79.99')
        },
        {
            'order_id': '104',
            'user_id': 'test_user',
            'customer_name': 'Test User',
            'status': 'DELIVERED',
            'shipping_address': '11200 Domain Dr, Austin, TX 78758',
            'order_date': '2026-03-01',
            'delivered_date': '2026-03-08',
            'items': [
                {'name': 'Smart Watch Series 5', 'price': Decimal('299.99'), 'qty': 1}
            ],
            'total': Decimal('299.99')
        },
        {
            'order_id': '105',
            'user_id': 'test_user',
            'customer_name': 'Test User',
            'status': 'RETURNED',
            'shipping_address': '3000 S Lamar Blvd, Austin, TX 78704',
            'order_date': '2026-03-05',
            'return_reason': 'Defective product',
            'items': [
                {'name': 'Portable Bluetooth Speaker', 'price': Decimal('59.99'), 'qty': 1}
            ],
            'total': Decimal('59.99')
        },
        {
            'order_id': '106',
            'user_id': 'test_user',
            'customer_name': 'Test User',
            'status': 'REFUNDED',
            'shipping_address': '1600 Amphitheatre Pkwy, Mountain View, CA 94043',
            'order_date': '2026-02-20',
            'refund_amount': Decimal('119.98'),
            'refund_date': '2026-02-28',
            'items': [
                {'name': 'Wireless Ergonomic Mouse', 'price': Decimal('69.99'), 'qty': 1},
                {'name': 'USB-C Hub (7-in-1)', 'price': Decimal('49.99'), 'qty': 1}
            ],
            'total': Decimal('119.98')
        },
        {
            'order_id': '107',
            'user_id': 'test_user',
            'customer_name': 'Test User',
            'status': 'PENDING',
            'shipping_address': '350 5th Ave, New York, NY 10118',
            'order_date': '2026-03-14',
            'estimated_delivery': '2026-03-22',
            'items': [
                {'name': 'Noise-Cancelling Earbuds Pro', 'price': Decimal('199.99'), 'qty': 1}
            ],
            'total': Decimal('199.99')
        },
        {
            'order_id': '108',
            'user_id': 'test_user',
            'customer_name': 'Test User',
            'status': 'PROCESSING',
            'shipping_address': '233 S Wacker Dr, Chicago, IL 60606',
            'order_date': '2026-03-15',
            'estimated_delivery': '2026-03-23',
            'items': [
                {'name': '27" 4K Monitor', 'price': Decimal('399.99'), 'qty': 1}
            ],
            'total': Decimal('399.99')
        },
        {
            'order_id': '109',
            'user_id': 'test_user',
            'customer_name': 'Test User',
            'status': 'SHIPPED',
            'shipping_address': '700 Clark Ave, St. Louis, MO 63102',
            'order_date': '2026-03-15',
            'estimated_delivery': '2026-03-24',
            'tracking_number': 'FEDEX_987654',
            'items': [
                {'name': 'Mechanical Numpad', 'price': Decimal('34.99'), 'qty': 1},
                {'name': 'Desk Mat (XXL)', 'price': Decimal('29.99'), 'qty': 1}
            ],
            'total': Decimal('64.98')
        },
        {
            'order_id': '110',
            'user_id': 'test_user',
            'customer_name': 'Test User',
            'status': 'DELIVERED',
            'shipping_address': '1 Infinite Loop, Cupertino, CA 95014',
            'order_date': '2026-03-02',
            'delivered_date': '2026-03-09',
            'items': [
                {'name': 'Thunderbolt 4 Dock', 'price': Decimal('249.99'), 'qty': 1}
            ],
            'total': Decimal('249.99')
        }
    ]


    # Final seeding for Orders table
    orders_table = dynamodb.Table(table_name)
    with orders_table.batch_writer() as batch:
        for order in dummy_orders:
            batch.put_item(Item=order)

            
    print(f"Successfully seeded {len(dummy_orders)} enriched records into the Orders table!")
    print("Orders:")
    for o in dummy_orders:
        items_str = ", ".join([i['name'] for i in o['items']])
        print(f"  #{o['order_id']} ({o['status']}) - ${o['total']} - {items_str}")

if __name__ == '__main__':
    setup_database()
