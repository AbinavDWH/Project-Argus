import pika
import os
import json
import logging
from pymongo import MongoClient
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Connect to MongoDB
MONGO_URI = os.getenv('MONGO_URI', 'mongodb://localhost:27017/')
mongo_client = MongoClient(MONGO_URI)
db = mongo_client.get_default_database(default='pulse_datalake')
events_col = db['raw_events']
metrics_col = db['metrics']

def connect_rabbitmq():
    """Connect to RabbitMQ and return the connection and channel."""
    rabbitmq_url = os.getenv('RABBITMQ_URL', 'amqp://localhost:5672/')
    connection = pika.BlockingConnection(pika.URLParameters(rabbitmq_url))
    channel = connection.channel()
    
    # Declare exchange
    channel.exchange_declare(exchange='events', exchange_type='topic', durable=True)
    
    # Declare queues
    channel.queue_declare(queue='analytics_queue', durable=True)
    
    # Bind queue
    channel.queue_bind(exchange='events', queue='analytics_queue', routing_key='#')
    
    return connection, channel

def process_github_event(event_data):
    """Process a GitHub event to calculate metrics."""
    # Example logic for PR or commit events
    event_type = event_data.get('event_type')
    employee_uuid = event_data.get('employee_uuid')
    
    if not employee_uuid:
        return
        
    logger.info(f"Processing GitHub {event_type} for user {employee_uuid}")
    
    if event_type == 'pull_request':
        # Analyze AST complexity with tree-sitter (returns full breakdown)
        from ast_parser import analyze_complexity
        ast_summary = analyze_complexity(event_data, return_details=True)
        complexity_delta = ast_summary["cyclomatic_delta"]
        
        # Analyze quality via SonarQube + defect injection via Jira
        from sonar_client import analyze_quality
        quality_metrics = analyze_quality(event_data)
        
        # Store metrics (scalar fields kept for backward compat)
        metrics = {
            'employee_uuid': employee_uuid,
            'source': 'github',
            'event_type': event_type,
            'complexity_delta': complexity_delta,
            'ast_metrics': ast_summary,
            'quality': quality_metrics,
            'bugs_injected': quality_metrics.get('bugs_injected', 0),
            'sonar_available': quality_metrics.get('sonar_available', False),
            'timestamp': event_data.get('timestamp')
        }
        metrics_col.insert_one(metrics)
        logger.info(f"Inserted metrics for {employee_uuid}")

def process_jira_event(event_data):
    """Process a Jira event to calculate velocity metrics."""
    event_type = event_data.get('event_type')
    employee_uuid = event_data.get('employee_uuid')
    
    if not employee_uuid:
        return
        
    logger.info(f"Processing Jira {event_type} for user {employee_uuid}")
    
    if 'issue_updated' in event_type:
        from velocity_calc import calculate_velocity
        velocity_result = calculate_velocity(event_data)
        effective_points = velocity_result.get('effective_points', 0)
        
        if effective_points > 0:
            metrics = {
                'employee_uuid': employee_uuid,
                'source': 'jira',
                'event_type': event_type,
                'velocity_delta': effective_points,
                'velocity_metrics': velocity_result,
                'functional_ratio': velocity_result.get('functional_ratio', 1.0),
                'discount_factor': velocity_result.get('discount_factor', 1.0),
                'git_available': velocity_result.get('git_available', False),
                'timestamp': event_data.get('timestamp')
            }
            metrics_col.insert_one(metrics)
            logger.info(
                f"Updated velocity for {employee_uuid}: "
                f"effective={effective_points} "
                f"(raw={velocity_result.get('raw_story_points', 0)}, "
                f"discount={velocity_result.get('discount_factor', 1.0)})"
            )

def callback(ch, method, properties, body):
    try:
        event_data = json.loads(body)
        
        # Load the raw event payload from MongoDB using the ID if available
        event_id = event_data.get('id')
        if event_id:
            from bson import ObjectId
            try:
                raw_event = events_col.find_one({'_id': ObjectId(event_id)})
                if raw_event and 'payload' in raw_event:
                    event_data['payload'] = raw_event['payload']
            except Exception as mongo_err:
                logger.error(f"Failed to fetch raw event from MongoDB for ID {event_id}: {mongo_err}")
                
        source = event_data.get('source')
        
        if source == 'github':
            process_github_event(event_data)
        elif source == 'jira':
            process_jira_event(event_data)
            
        # Acknowledge the message
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except Exception as e:
        logger.error(f"Error processing message: {e}")
        # Reject and requeue
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)

def main():
    try:
        connection, channel = connect_rabbitmq()
        logger.info("Analytics Engine started. Listening for messages...")
        channel.basic_consume(queue='analytics_queue', on_message_callback=callback)
        channel.start_consuming()
    except KeyboardInterrupt:
        logger.info("Stopping Analytics Engine...")
        if 'connection' in locals() and connection.is_open:
            connection.close()
    except Exception as e:
        logger.error(f"Failed to start: {e}")

if __name__ == '__main__':
    main()
