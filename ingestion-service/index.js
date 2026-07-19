const express = require('express');
const { connectDB } = require('./db');
const { connectRabbitMQ, publishEvent } = require('./rabbitmq');
const { resolveIdentity } = require('./identity');

const app = express();
app.use(express.json());

const PORT = process.env.PORT || 3001;

// ─── Webhook Endpoints ────────────────────────────────────────────────────────

app.post('/webhooks/github', async (req, res) => {
  const event = req.headers['x-github-event'];
  const payload = req.body;
  
  if (!payload || !payload.sender) {
    return res.status(400).send('Invalid GitHub payload');
  }

  // 1. Identity Resolution
  const username = payload.sender.login;
  const email = payload.head_commit?.author?.email || null;
  const employee_uuid = await resolveIdentity('github', username, email);

  // 2. Data Lake Storage
  const db = await connectDB();
  const rawPayload = {
    source: 'github',
    event_type: event,
    employee_uuid,
    received_at: new Date(),
    payload
  };
  const result = await db.collection('raw_events').insertOne(rawPayload);

  // 3. Publish to Event Bus
  const eventMsg = {
    id: result.insertedId,
    source: 'github',
    event_type: event,
    employee_uuid,
    repository: payload.repository?.full_name,
    timestamp: new Date().toISOString()
  };
  await publishEvent(`github.${event}`, eventMsg);

  res.status(202).send({ status: 'Accepted', event_id: result.insertedId });
});

app.post('/webhooks/jira', async (req, res) => {
  const payload = req.body;
  const event = payload.webhookEvent; // e.g. jira:issue_updated

  if (!payload || !payload.user) {
    return res.status(400).send('Invalid Jira payload');
  }

  // 1. Identity Resolution
  const username = payload.user.displayName || payload.user.accountId;
  const email = payload.user.emailAddress;
  const employee_uuid = await resolveIdentity('jira', username, email);

  // 2. Data Lake Storage
  const db = await connectDB();
  const rawPayload = {
    source: 'jira',
    event_type: event,
    employee_uuid,
    received_at: new Date(),
    payload
  };
  const result = await db.collection('raw_events').insertOne(rawPayload);

  // 3. Publish to Event Bus
  const eventMsg = {
    id: result.insertedId,
    source: 'jira',
    event_type: event,
    employee_uuid,
    issue_key: payload.issue?.key,
    timestamp: new Date().toISOString()
  };
  await publishEvent(`jira.${event.replace(':', '.')}`, eventMsg);

  res.status(202).send({ status: 'Accepted', event_id: result.insertedId });
});

// ─── Initialization ────────────────────────────────────────────────────────────

async function start() {
  try {
    await connectDB();
    await connectRabbitMQ();
    app.listen(PORT, () => {
      console.log(`🚀 Ingestion Service running on port ${PORT}`);
    });
  } catch (err) {
    console.error('Failed to start service:', err);
    process.exit(1);
  }
}

start();
