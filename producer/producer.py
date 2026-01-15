#Import requirements
import time
import json
import requests
from kafka import KafkaProducer
from kafka.errors import KafkaError

#Define variables for API
API_KEY="d59vvjhr01qu56mv9rcgd59vvjhr01qu56mv9rd0"
BASE_URL = "https://finnhub.io/api/v1/quote"
SYMBOLS = ["NVDA", "AAPL", "MSFT", "TSLA", "GOOGL", "AMZN"]

#Initial Producer
producer = KafkaProducer (
    bootstrap_servers=["localhost:29092"],
    value_serializer=lambda v: json.dumps(v).encode("utf-8"),
    api_version=(0, 10, 1),  # Specify API version
    request_timeout_ms=30000,  # Increase timeout to 30 seconds
    metadata_max_age_ms=300000,  # Refresh metadata every 5 minutes
    retries=3,  # Retry failed sends
    acks='all'  # Wait for all replicas to acknowledge
)
print("Producer initialized!")

#Retrive Data
def fetch_quote(symbol):
    url = f"{BASE_URL}?symbol={symbol}&token={API_KEY}"
    try:
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        data["symbol"] = symbol
        data["fetched_at"] = int (time.time())
        return data
    except Exception as e:
        print(f"Error fetching {symbol}: {e}")
        return None

#Looping and Pushing to Stream
while True:
    for symbol in SYMBOLS:
        quote = fetch_quote(symbol)
        if quote:
            try:
                print(f"Producing: {quote}")
                # Send message and wait for completion to trigger metadata fetch
                future = producer.send("stock-quotes", value=quote)
                # Wait for the send to complete (this triggers metadata fetch)
                record_metadata = future.get(timeout=10)
                print(f"Sent to topic: {record_metadata.topic}, partition: {record_metadata.partition}, offset: {record_metadata.offset}")
            except KafkaError as e:
                print(f"Kafka error while sending message: {e}")
            except Exception as e:
                print(f"Unexpected error: {e}")
    producer.flush()  # Ensure all messages are sent
    time.sleep(5)