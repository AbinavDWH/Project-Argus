const amqp = require('amqplib');

const RABBITMQ_URL = process.env.RABBITMQ_URL || 'amqp://pulse_user:pulse_pass@localhost:5672';
let channel;

async function connectRabbitMQ() {
  try {
    const connection = await amqp.connect(RABBITMQ_URL);
    channel = await connection.createChannel();
    await channel.assertExchange('events', 'topic', { durable: true });
    console.log('✅ Connected to RabbitMQ');
  } catch (err) {
    console.error('RabbitMQ Connection Error:', err);
    setTimeout(connectRabbitMQ, 5000);
  }
}

async function publishEvent(routingKey, payload) {
  if (!channel) return;
  channel.publish('events', routingKey, Buffer.from(JSON.stringify(payload)), {
    persistent: true
  });
  console.log(`📤 Published event to ${routingKey}`);
}

module.exports = { connectRabbitMQ, publishEvent };
