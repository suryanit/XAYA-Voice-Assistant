# Local Demo Guide

Follow these steps to run Xaya on your local machine with full Amazon Bedrock and DynamoDB integration.

## 1. Environment Setup
You will need an AWS account with access to Amazon Bedrock (Nova models) and DynamoDB.

Create a `.env` file in the project root:
```bash
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_DEFAULT_REGION=us-east-1
```

Note: Ensure your credentials have permissions for `AmazonBedrockFullAccess` and `AmazonDynamoDBFullAccess`.

## 2. Launching the System
Run the following command from the root directory to start the stack:
```bash
docker-compose up --build -d
```
This starts both the FastAPI backend and the Vite frontend.

## 3. Database Seeding
Populate the DynamoDB tables with sample data:
```bash
docker exec hackathon-backend-1 python seed_db.py
```
This script creates the necessary tables and adds sample orders (Pending, Shipped, Delivered) and support policies.

## 4. Testing the Assistant
1. Open **http://localhost:5173** in your browser.
2. Click **Login** to start a session.
3. Interaction: Click the **Mic** button once to record, and click it again to stop and send.
4. Voice scenarios to try:
   - "What is the status of my latest order?"
   - "I'd like to cancel an order." (Xaya will prompt for the ID)
   - "Cancel order 101." (A pending order)
   - "What is your return policy?"

Review the **Action Log** and **Reasoning** sections on the right side of the dashboard to see the model's decision-making process in real-time.
