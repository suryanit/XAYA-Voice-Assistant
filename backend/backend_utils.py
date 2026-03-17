import os
import boto3
from decimal import Decimal

# Shared AWS DynamoDB Resource
def get_dynamodb_resource():
    """Returns a DynamoDB resource configured from environment variables."""
    return boto3.resource('dynamodb', region_name=os.getenv('AWS_DEFAULT_REGION', 'us-east-1'))

def clean_decimal(val):
    """
    Recursively converts DynamoDB Decimal types to standard Python floats or ints.
    This is required for JSON serialization as Decimal is not supported by default.
    """
    if isinstance(val, Decimal):
        # Use int if exact, else float
        return int(val) if val % 1 == 0 else float(val)
    if isinstance(val, list):
        return [clean_decimal(x) for x in val]
    if isinstance(val, dict):
        return {k: clean_decimal(v) for k, v in val.items()}
    return val

def format_db_error(e):
    """Standardizes database error messages."""
    return f"Database error occurred: {str(e)}"
