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

    def desk_view(self) -> NativeDeskView:
        return read(self.campaign)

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
        """[designed: T356, #570] Tick or untick one computer fixture of the coming round on the shared pipe (T354): the job's reply is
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

    def fixture_list(self, country=None):
        if country is not None:
            raise ValueError('Open country fixtures from Team info.')
        return read_fixtures(self.campaign)

    def summary(self):
        view = self.desk_view()
        stage = STAGES.get(view.stage, view.stage_word)
        return {'country': view.team.name, 'manager': view.manager.name.strip() or MANAGER,
                'year_stage': f'{view.year} · {stage}' if stage else str(view.year),
                'next': view.fixture.opponent.name if view.fixture is not None else 'No scheduled match'}
