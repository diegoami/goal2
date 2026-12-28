// [T435, #1273] The big clock at a stop, as goal2/game/match_board.py `minutes_left`: 45 at half time, 15 at that of extra time, 0 at the end and before extra time.
// [confirmed: t156-119-halftime-board.png, m244-extra-time-halftime.png, m244-extra-time-menu.png, t156-192-fulltime-board.png]
export function minutesLeft(phase, minute) {
  if (phase === "extra" || phase === "full") return 0;
  if (phase === "half") return minute > 90 ? 15 : 45;
  return Math.max(0, (minute > 90 ? 121 : 91) - minute);
}
