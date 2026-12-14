"""[designed: T183h/#1003] Parent validation for staged assistant receipts."""
import json

from goal2.game.engine_server import ProtocolError
from goal2.game.season import canonical_hash


def hex_word(value, length):
    return type(value) is str and len(value) == length and all(char in '0123456789abcdef' for char in value)


def check_observation(observation, output_hash):
    fields = {'call_number', 'status', 'input_hash', 'output_hash', 'played_fixtures', 'news_pages', 'rng_words'}
    if (not isinstance(observation, dict) or set(observation) != fields
            or type(observation['call_number']) is not int or observation['call_number'] < 0
            or observation['status'] not in ('ready', 'complete')
            or not hex_word(observation['input_hash'], 64) or observation['output_hash'] != output_hash
            or observation['played_fixtures'] != () or observation['news_pages'] != ()
            or not isinstance(observation['rng_words'], tuple) or len(observation['rng_words']) != 2
            or any(type(word) is not int or not 0 <= word <= 65535 for word in observation['rng_words'])):
        raise ProtocolError('invalid native assistant boundary observation')


def check_selection(selection):
    fields = {'allowed', 'refusal', 'changed', 'recruited', 'country', 'manager'}
    # [designed: T338] a 22-place squad's request also gets its two extra places (words, None for a vacancy)
    if isinstance(selection, dict) and 'extra_squad' in selection:
        fields = fields | {'extra_squad'}
    if (not isinstance(selection, dict) or set(selection) != fields
            or type(selection['allowed']) is not bool or type(selection['changed']) is not bool
            or type(selection['country']) is not int or not 1 <= selection['country'] <= 128
            or type(selection['manager']) is not int or not 1 <= selection['manager'] <= 6):
        raise ProtocolError('invalid native assistant selection')
    recruited = selection['recruited']
    if (not isinstance(recruited, list) or len(recruited) > 20
            or any(type(word) is not int or not 1 <= word <= 3060 for word in recruited)
            or len(set(recruited)) != len(recruited) or (recruited and not selection['changed'])):
        raise ProtocolError('invalid native assistant recruits')
    extras = selection.get('extra_squad')
    if 'extra_squad' in selection:
        filled = [word for word in extras if word is not None] if isinstance(extras, list) else None
        if (filled is None or len(extras) != 2 or len(set(filled)) != len(filled)
                or any(type(word) is not int or not 1 <= word <= 3060 for word in filled)
                or (filled and not selection['allowed'])):
            raise ProtocolError('invalid native assistant extra places')
    if selection['allowed']:
        if selection['refusal'] is not None:
            raise ProtocolError('allowed native assistant selection has a refusal')
    elif selection['refusal'] not in ('tour', 'finals') or selection['changed'] or recruited:
        raise ProtocolError('invalid native assistant refusal')


def check_proposal(proposal, number, input_hash):
    fields = {'id', 'worker', 'prepare_request', 'input_hash', 'output_hash'}
    if (not isinstance(proposal, dict) or set(proposal) != fields
            or type(proposal['id']) is not int or proposal['id'] < 1
            or type(proposal['prepare_request']) is not int or proposal['prepare_request'] != number
            or not hex_word(proposal['worker'], 32) or proposal['input_hash'] != input_hash
            or not hex_word(proposal['output_hash'], 64)):
        raise ProtocolError('invalid native assistant proposal')


def decode_candidate(payload, output_hash):
    try:
        value = json.loads(payload.decode('utf-8'))
        if (isinstance(value, dict) and value.get('schema') == 'original_match.state/2'
                and canonical_hash(value) == output_hash):
            return value
    except (ValueError, TypeError) as exc:
        raise ProtocolError('invalid native assistant state payload') from exc
    raise ProtocolError('native assistant state differs from its proposal')
