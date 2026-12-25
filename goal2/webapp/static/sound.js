// [designed: #431, T398] The match's sounds, goal2's own (goal2/ui/match_sound.py; the build writes them): a kick when the ball leaves a player's feet, the whistle at a stop.
import { settings } from "./shell.js";

const cues = {};
let context, feet = 0;                                 // the pitch slot of the player whose feet the ball was last at
const cue = async name => context.decodeAudioData(await (await fetch(`${name}.wav`)).arrayBuffer());
/** A sound that cannot be played is left out: no output, or a browser that waits for a key first. */
async function play(name) {
  if (settings.muted) return;
  try {
    context ??= new AudioContext();
    const source = context.createBufferSource(), volume = context.createGain();
    source.buffer = await (cues[name] ??= cue(name));
    volume.gain.value = 0.5;
    source.connect(volume).connect(context.destination);
    source.start();
  } catch { delete cues[name]; }
}
/** A sample that has been shown, in order. [measured: T398, a first match of Chile, 2,501 samples] In play the sample's holder is never nobody, so the
    kick is the visible ball two cells or more away from the player who had it at his feet: 207 of them, beside 194 passes, shots and clearances told. */
export function heard({ officials, ball: [x, y, hidden], players }) {
  const away = slot => Math.max(Math.abs(players[slot - 1][4] - x), Math.abs(players[slot - 1][5] - y)), { holder } = officials;
  if (feet && !hidden && away(feet) > 1) { feet = 0; play("kick"); }
  if (hidden) feet = 0; else if (holder >= 1 && holder <= 22 && away(holder) <= 1) feet = holder;
}
export function whistle() { feet = 0; play("whistle"); }
