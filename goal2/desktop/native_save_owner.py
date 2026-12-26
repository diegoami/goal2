"""[designed: T170az] The explicit native campaign's named-save owner."""

from goal2.desktop.model import MANAGER, STAGES
from goal2.desktop.native_desk_fixtures import read as read_fixtures
from goal2.desktop.native_desk_view import NativeDeskView, read
from goal2.game.season_publication import SeasonCampaign


class NativeSaveOwner:
    def __init__(self, campaign):
        if not isinstance(campaign, SeasonCampaign):
            raise ValueError('A native save needs a committed season campaign.')
        self.campaign = campaign
        self.save_name = None
        self.save_path = None
        self.saved = None
        self.saved_capacity = campaign.squad_capacity   # [designed: T334] a resize is a change to save
        self.saved_extras = campaign.extra_squad        # [designed: T343, #1118] so is a filled or emptied extra place

    @property
    def unsaved(self):
        # the extra places and the capacity are an overlay beside the state (T334, T335): the revision does not move for them
        return (self.saved != self.campaign.revision or self.saved_capacity != self.campaign.squad_capacity
                or self.saved_extras != self.campaign.extra_squad)

    def desk_view(self, *, data_path=None) -> NativeDeskView:
        return read(self.campaign, data_path=data_path)

    def rename_manager(self, text, *, revision, manager):
        """[designed: T170cb] Publish a verified name from the opening Desk revision."""
        from goal2.game.native_manager_name import rename_manager

        campaign = self.campaign
        state, ledger = campaign.committed_snapshot()
        if type(revision) is not int or revision != len(ledger):
            raise ValueError('The manager name edit is stale. Reopen the name line.')
        edit = rename_manager(state, text, manager=manager)
        if self.campaign is not campaign:
            raise ValueError('The manager name edit is stale. Reopen the name line.')
        campaign.publish_management(edit['state'], action='manager-name', revision=revision,
                                    input_hash=edit['input_hash'], output_hash=edit['output_hash'])
        return edit['name'].strip()

    def start_fixture_watch(self, number):
        """[designed: T356, #570] Tick or untick one computer fixture of the stage on the shared pipe (T354): the job's reply is
        published by `finish_fixture_watch`."""
        from goal2.game.native_squad_job import NativeSquadJob
        return NativeSquadJob(self, self.campaign.state, self.campaign.revision, 'fixture_watch', fixture=number)

    def finish_fixture_watch(self, reply):
        """Publish the one-byte edit of a verified reply and say whether the fixture is now watched."""
        campaign = self.campaign
        if reply['revision'] != campaign.revision or reply['input_hash'] != campaign.canonical_hash:
            raise ValueError('The fixture list changed: open it again.')
        campaign.publish_management(reply['state'], action='fixture-watch', revision=reply['revision'],
                                    input_hash=reply['input_hash'], output_hash=reply['output_hash'])
        return reply['watch']

    def start_friendly_edit(self, number, opponent=None):
        """[designed: T357, #571] Cancel (`opponent` None) or rearrange the manager's own friendly on the shared pipe; the reply is published by
        `finish_friendly_edit`."""
        from goal2.game.native_squad_job import NativeSquadJob
        return NativeSquadJob(self, self.campaign.state, self.campaign.revision, 'friendly_edit', fixture=number, opponent=opponent)

    def finish_friendly_edit(self, reply):
        """Publish a verified reply; returns 'cancelled', 'rearranged' or 'refused' (the original keeps the friendly cancelled)."""
        campaign = self.campaign
        if reply['revision'] != campaign.revision or reply['input_hash'] != campaign.canonical_hash:
            raise ValueError('The fixture list changed: open it again.')
        if reply['refused']:
            return 'refused'
        action = 'friendly-cancel' if reply['opponent'] is None else 'friendly-rearrange'
        campaign.publish_management(reply['state'], action=action, revision=reply['revision'],
                                    input_hash=reply['input_hash'], output_hash=reply['output_hash'])
        return 'cancelled' if reply['opponent'] is None else 'rearranged'

    def friendly_opponents(self):
        """[(number, name)] in the original picker's order (`native_friendly_edit.picker_order`), without the manager's own country."""
        from goal2.core.views import Memory
        from goal2.engine.original_match import Image
        from goal2.game import engine_tables
        from goal2.game.native_friendly_edit import picker_order

        image = Image.from_state(self.campaign.committed_snapshot()[0], engine_tables.load())
        country, = image.managed_countries()
        memory = Memory(image)
        return [(number, memory.country_name(number)) for number in picker_order(image)[1:] if number and number != country]

    def fixture_list(self, country=None):
        if country is not None:
            raise ValueError('Open country fixtures from Team info.')
        return read_fixtures(self.campaign)

    def stage_fixtures(self):
        """[designed: owner, 2026-12-26, #1229; T406] Every match still to come in the stage, the coming round's marked."""
        return read_fixtures(self.campaign, whole_stage=True)

    def summary(self):
        view = self.desk_view()
        stage = STAGES.get(view.stage, view.stage_word)
        return {'country': view.team.name, 'manager': view.manager.name.strip() or MANAGER,
                'year_stage': f'{view.year} · {stage}' if stage else str(view.year),
                'next': view.fixture.opponent.name if view.fixture is not None else 'No scheduled match'}
