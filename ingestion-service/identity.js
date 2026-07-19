const { v4: uuidv4 } = require('uuid');
const { connectDB } = require('./db');

/**
 * Maps a given username and source (e.g., github, jira) to a unified employee_uuid.
 * If the user doesn't exist in the identity map, it creates a new one.
 */
async function resolveIdentity(source, username, email) {
  const db = await connectDB();
  const identityCollection = db.collection('identities');

  // Find existing mapping
  const query = {};
  if (email) query.email = email;
  else query[`aliases.${source}`] = username;

  let identity = await identityCollection.findOne(query);

  if (!identity) {
    const uuid = uuidv4();
    identity = {
      employee_uuid: uuid,
      email: email || `${username}@unknown.local`,
      aliases: {
        [source]: username
      },
      createdAt: new Date()
    };
    await identityCollection.insertOne(identity);
    console.log(`👤 Created new identity for ${username} (${uuid})`);
  } else {
    // Update alias if not present
    if (!identity.aliases[source] || identity.aliases[source] !== username) {
      await identityCollection.updateOne(
        { _id: identity._id },
        { $set: { [`aliases.${source}`]: username } }
      );
    }
  }

  return identity.employee_uuid;
}

module.exports = { resolveIdentity };
