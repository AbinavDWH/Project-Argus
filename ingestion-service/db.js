const { MongoClient } = require('mongodb');

const MONGO_URL = process.env.MONGO_URI || process.env.MONGO_URL || 'mongodb://root:rootpassword@localhost:27017';
const DB_NAME = 'pulse_datalake';

let db;

async function connectDB() {
  if (db) return db;
  const client = new MongoClient(MONGO_URL);
  await client.connect();
  console.log('✅ Connected to MongoDB');
  db = client.db(DB_NAME);
  return db;
}

module.exports = { connectDB };
