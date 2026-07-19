import logging

logger = logging.getLogger(__name__)

def calculate_velocity(event_data):
    """
    Calculate story points completed per sprint, with a "squashed commit" filter.
    """
    logger.info("Calculating velocity from Jira payload")
    
    payload = event_data.get('payload', {})
    issue = payload.get('issue', {})
    fields = issue.get('fields', {})
    
    # Story points custom field (varies by Jira instance, using a dummy field name for this example)
    story_points = fields.get('customfield_10016', 0)
    
    status = fields.get('status', {}).get('name')
    
    # If the ticket is moved to Done, calculate the velocity
    if status == 'Done':
        # Here we would implement the "squashed commit filter" logic by querying Git commits associated with the Jira ticket
        # For example, counting effective functional commits rather than micro-commits like "fix typo"
        effective_points = story_points
        return effective_points
    
    return 0
