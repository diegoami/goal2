"""[designed: T170ay] Versioned persistence for a committed native campaign."""

import base64
from dataclasses import asdict
import json
from pathlib import Path
import zlib

from goal2.engine.original_match.image import Image, MEM_BASE, STATE_SCHEMA
from goal2.engine.original_match.machine import MEM_SIZE
from goal2.engine.original_match.port.tables import MODULE_SIZE
from goal2.game import engine_tables, name_intent, native_extended
from goal2.game.save_file import write_atomic
from goal2.game.season import canonical_hash
from goal2.game.season_publication import PublishedCall, PublishedManagementEdit, SeasonCampaign


FORMAT = 'goal2-native-season'
VERSION = 1
MANAGEMENT_VERSION = 2
_STATE_FIELDS = {'schema', 'load', 'header', 'tables_sha256', 'initialised', 'code_data', 'memory'}
_DOCUMENT_FIELDS = {'format', 'version', 'state', 'sha256'}
_NAME_INTENT = 'display_name_intent'
_EXTENDED = 'squad'   # [designed: T334] present only when the capacity is not twenty
_HISTORY_TYPES = {'round': PublishedCall, 'management': PublishedManagementEdit}
# [designed: T170ay] Retain the T111 image tail (17,055,744 bytes with memory).
# The document limit allows base64 expansion of the bounded image and its ledger.
_MAX_MEMORY = 32 * 1024 * 1024
_MAX_DOCUMENT = 48 * 1024 * 1024


class NativeSeasonSaveError(ValueError):
    """The native campaign could not be read, validated or written."""


def _validate_state(state):
    if not isinstance(state, dict) or set(state) != _STATE_FIELDS or state['schema'] != STATE_SCHEMA:
        raise ValueError('expected native state/2 fields')
    load = state['load']
    if type(load) is not int or load < 0 or load * 16 + MODULE_SIZE > MEM_SIZE:
        raise ValueError('invalid native load segment')
    if len(bytes.fromhex(state['header'])) != MEM_BASE:
        raise ValueError('invalid memory header')
    compressed = base64.b64decode(state['memory'], validate=True)
    decoder = zlib.decompressobj()
    memory_size = len(decoder.decompress(compressed, _MAX_MEMORY + 1))
    if not MEM_SIZE <= memory_size <= _MAX_MEMORY:
        raise ValueError('invalid native memory size')
    if not decoder.eof or decoder.unused_data:
        raise ValueError('invalid compressed native memory')
    image = Image.from_state(state, engine_tables.load())
    if len(image.managed_countries()) != 1:
        raise ValueError('a native save needs one managed country')


def _unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicated native save fields')
    return result


def _history_records(rows):
    for row in rows:
        if not isinstance(row, dict) or type(row.get('kind')) is not str or row['kind'] not in _HISTORY_TYPES:
            raise ValueError('invalid native history kind')
        record_type = _HISTORY_TYPES[row['kind']]
        yield record_type(**{name: value for name, value in row.items() if name != 'kind'})


def decode(raw, *, view=None):
    """Read the committed campaign without opening a worker or invoking a view."""
    if len(raw) > _MAX_DOCUMENT:
        raise NativeSeasonSaveError('native save exceeds its size limit')
    try:
        document = json.loads(raw, object_pairs_hook=_unique_fields)
        if (not isinstance(document, dict) or document.get('format') != FORMAT
                or type(document.get('version')) is not int
                or document['version'] not in (VERSION, MANAGEMENT_VERSION)):
            raise ValueError('unsupported native save format or version')
        version = document['version']
        records_key = 'published' if version == VERSION else 'history'
        if set(document) - {_EXTENDED, _NAME_INTENT} != _DOCUMENT_FIELDS | {records_key}:
            raise ValueError('invalid native save fields')
        digest = document.pop('sha256')
        if digest != canonical_hash(document):
            raise ValueError('native save checksum differs')
        try:
            state = document['state']
            _validate_state(state)
        except (ValueError, TypeError, IndexError, KeyError, zlib.error) as exc:
            raise ValueError(f'invalid native state: {exc}') from exc
        rows = document[records_key]
        if not isinstance(rows, list):
            raise ValueError('invalid native ledger')
        records = (PublishedCall(**row) for row in rows) if version == VERSION else _history_records(rows)
        extended = {}
        if _EXTENDED in document:
            capacity, slots = native_extended.from_data(document[_EXTENDED], state)
            extended = {'capacity': capacity, 'extra_squad': slots}
        campaign = SeasonCampaign.from_committed(state, records, view, **extended)
        if _NAME_INTENT in document:
            campaign.remember_explicit_names(name_intent.from_data(document[_NAME_INTENT]))
        return campaign
    except (ValueError, TypeError, RecursionError) as exc:
        raise NativeSeasonSaveError(f'cannot read native save: {exc}') from exc


def encode(campaign):
    """Encode and validate the campaign's one committed snapshot."""
    state, history = campaign.committed_snapshot()
    if any(isinstance(row, PublishedManagementEdit) for row in history):
        document = {'format': FORMAT, 'version': MANAGEMENT_VERSION, 'state': state,
                    'history': [dict(kind='round' if isinstance(row, PublishedCall) else 'management', **asdict(row))
                                for row in history]}
    else:
        document = {'format': FORMAT, 'version': VERSION, 'state': state,
                    'published': [asdict(row) for row in history]}
    squad = native_extended.to_data(campaign.squad_capacity, campaign.extra_squad, state)
    if squad is not None:
        document[_EXTENDED] = squad
    if campaign.name_intent:
        document[_NAME_INTENT] = {str(word): digest for word, digest in campaign.name_intent.items()}
    try:
        document['sha256'] = canonical_hash(document)
        raw = json.dumps(document, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('ascii')
    except (ValueError, TypeError, RecursionError) as exc:
        raise NativeSeasonSaveError(f'cannot serialize native save: {exc}') from exc
    decode(raw)
    return raw


def load(path, *, view=None):
    try:
        with Path(path).open('rb') as stream:
            return read(stream, view=view)
    except OSError as exc:
        raise NativeSeasonSaveError(f'cannot read native save {path}: {exc}') from exc


def read(stream, *, view=None):
    """Read bounded native save data from a file or archive member."""
    return decode(stream.read(_MAX_DOCUMENT + 1), view=view)


def save(path, campaign):
    raw = encode(campaign)
    try:
        write_atomic(Path(path), raw)
    except OSError as exc:
        raise NativeSeasonSaveError(f'cannot write native save {path}: {exc}') from exc
