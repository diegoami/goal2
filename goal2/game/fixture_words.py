"""[designed: T178, T356, T357, T388; moved here by T395] The fixture list's words, without the window: the desktop's S11
(goal2/ui/s11_fixtures.py) and the web app's (goal2/webapp/host.py) say these."""

CHECK = "✓"   # [confirmed: t156-224-fixture-list.png, the mark on the watched row]
LATER_WATCH = ("Watching another country's match comes later (#570): this route's engine plays only "
               "your own match watched.")
LATER_FRIENDLY = ("Cancelling or rearranging your own friendly comes later (#571): this route has no "
                  "call for it yet.")
# [confirmed: goal2-archaeology F023; static/goal-exe/named/seg_1771_05.c, 1771:6617 `mark_group_fixtures_managed`] The original itself
# marks every match of the managed country's group 0xFE, to be watched, when it builds the stage. [designed: #1201; T388] The list says
# so: the ✓ on a rival's match was taken for a tick that had moved.
TOGGLE_NOTE = ("✓ marks a match you will watch: your own, always, and the others you tick with Enter.\n"
               "The matches of your own group start ticked.")
EDIT_NOTE = ("✓ Watch match. Your group's matches start ticked; Enter changes any tick but your own.\n"
             "Enter cancels your friendly or picks a new opponent for a cancelled one.")
FRIENDLY_SAID = {"cancelled": "Your friendly is cancelled. Enter on it picks a new opponent.",
                 "rearranged": "Your friendly is arranged against the country you picked.",
                 "refused": "That country cannot take a friendly yet: its oldest match is still to be played. The friendly stays cancelled."}
STAGE_NOTE = ("✓ Watch match. Your group's matches start ticked; Enter changes any tick but your own.\n"
              "Under the line are the later rounds. A tick there waits for its round.")   # [designed: owner, 2026-12-26, #1229; T406]
OWN_WATCHED = "Your own matches are always watched: play next game on the desk kicks this one off."
NOTE = ("✓ marks a match you will watch: your own, always. The right column says what happens at kick-off; the rest "
        "comes later.")


def action(row, toggles=False, edits=False):
    """(what happens at kick-off, the Enter hint, Enter's answer) for one fixture row of the model.

    [confirmed: t156-224-fixture-list.png; M244-G1A-03 steps 4–5] The original prints what Enter will do for the
    highlighted row, and the wording follows the row. On this route your own match is started from the desk, so its
    caption says that rather than promising a watch this screen cannot perform."""
    if toggles and not row["own"]:
        # [designed: T356, #570; confirmed: T146, F030 section 3] the original's ✓ toggle: a ticked fixture is asked about and shown
        return ("watch match", "Auto result: Enter", "") if row["watch"] else ("auto result", "Watch match: Enter", "")
    if row["own"] and edits and row["kind"] == 1:
        # [designed: T357, #571; confirmed: T146] Enter on your own pending friendly cancels it, as the original's list does
        return "your match", "Cancel the friendly: Enter", ""
    if row["own"] and edits and row["kind"] == 0:
        return "cancelled", "Rearrange: Enter", ""
    if row["own"]:
        if row["kind"] == 1:
            return "your match", "Cancel or rearrange: later", LATER_FRIENDLY
        return "your match", "Play next game on the desk", OWN_WATCHED
    return "auto result", "Watch match: later", LATER_WATCH
