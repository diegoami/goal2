goal2 0.3.0 for Windows
=======================

What goal2 is
-------------
goal2 plays goal (version 2), the international football management game New Era
Software published in 1993, in a modern window. goal2 runs its own engine: a career
starts, plays its rounds and its matches and rolls over its seasons in goal2 itself,
and you watch a match on the pitch, make changes at half-time and on the bench, and
choose the tactics. On the fixture list you can tick another country's match to watch
it, and cancel or rearrange your own friendly. F2 renames a player, on the squad screens
and at the bench and the match menus.

goal2 is an independent project. It has no connection with New Era Software.

The file goal2 needs, and where it comes from
---------------------------------------------
goal2 contains no file of the original game. It needs one file of your own copy of
goal (version 2), from the folder you installed it in:

  GOAL.DAT   the game's data: the countries, the players, the competitions

Two more are taken too when the folder has them; neither is required:

  GOAL.HLP   the original's help file (the F1 screen)
  GOAL.EXE   the game's program; goal2 reads the title tune from it, and F9 mutes it

goal2 checks each file against the released game's own file and tells you which is
missing or is not the right one. Nothing is copied from a folder it refuses.

How to start
------------
1. Unzip this folder anywhere (a path with spaces is fine). Nothing is installed.
2. Double-click goal2.cmd.
3. The first time, goal2 asks for the folder of your goal (version 2): choose the
   folder that holds GOAL.DAT. goal2 checks it and copies it to its data folder
   (below). It does not ask again.
4. On the start window choose New career: the start year, a country, your manager's
   name, then Start. The management window opens on your first fixture.
5. "play next game" plays the next round. Kick off and watch to see your match on
   the pitch, or take the quick result.

Python is not needed: goal2 brings its own. goal2.cmd is the only file to start.

Where your files are
--------------------
  %LOCALAPPDATA%\goal2\data    the copies of GOAL.DAT (and GOAL.HLP, GOAL.EXE)
  %LOCALAPPDATA%\goal2\saves   your careers, one .g2game file each

Paste %LOCALAPPDATA%\goal2 into the Explorer address bar to open it. Save a career
with F7 in the management window; the start window lists and opens native saves.
Importing the original's files again never touches your saves. To remove goal2,
delete this folder and %LOCALAPPDATA%\goal2.

Known limits
------------
- Watched matches have short kick and whistle cues. F9 toggles sound. The title
  tune plays when GOAL.EXE is there.
- Squads have twenty or twenty-two places; two to six managers in one
  game is not offered yet.
- Careers of 0.2 go on in 0.3. If you are upgrading from 0.1, start a new career;
  your old save files stay in the saves folder.
- Windows only, 64-bit.
- Please report what goes wrong at https://github.com/diegoami/goal2/issues

goal2's source: https://github.com/diegoami/goal2
