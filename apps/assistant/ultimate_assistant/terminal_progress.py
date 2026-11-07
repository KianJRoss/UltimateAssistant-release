"""Public native-CLI commentary; never expose provider-private reasoning fields."""


def visible_commentary(payload):
    kind = payload.get('kind')
    if kind == 'step.agent_response':
        delta = True
    elif kind == 'text' or (kind == 'item.completed' and payload.get('item_type') == 'agent_message'):
        delta = False
    else:
        return None
    text = payload.get('text')
    if not isinstance(text, str) or not text:
        return None
    return {'text': text[:16000], 'delta': delta}
