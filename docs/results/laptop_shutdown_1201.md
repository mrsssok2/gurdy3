# Laptop shutdown during YOLO v3.3 training (2026-12-01) and the no-YOLO-on-laptop rule

**Rule (user, 2026-12-01): no YOLO training on this laptop. YOLO training runs on Vast only.** Rendering datasets in Gazebo on
the laptop is still allowed.

## What happened

`scripts/p9b_v33_night.sh all` was started by the user at 11:33 UTC (it was prepared for 2026-12-02) and took the GPU lock at 12:42:56.

* Render: synth_v33_far done, 240/240 scenes (`rendered.txt` last write 13:26:46 UTC; 1846 / 403 / 389 train / val / test images).
* Training: det_v33_s started from det_v32_s. Epoch 7/40 was written at 13:41:20 UTC (`data/p9b_v33/det_v33_s_results_cut_at_epoch7.csv`,
  a copy of the run's results.csv; `last.pt` 13:41:20).
* Shutdown: the laptop went off between 13:41:20 and 13:44:10 UTC.
  - Windows System log: Kernel-Power 41 at 13:44:10 UTC with BugcheckCode 0, PowerButtonTimestamp 0, SleepInProgress 0 and
    LongPowerButtonPressDetected false. That means no OS crash, no power button and no sleep.
  - Event 6008 says "unexpected".
  - WSL came back at 13:46:02.
* Power source changes (event 105) at 12:13:57, 12:14:16, 12:56:30 and 13:03:31 UTC during the run, then 13:44:17 and 13:44:59 after
  the reboot. The AC adapter state was flipping while the GPU trained.
* No minidump (the last ones are from 2026-11-14 and 11-17). No system monitor ran: `p9b_v33_night.sh` does not start
  `scripts/sys_monitor.py`, although INC-20261129-01 asked for one. The batch log `/tmp/p9b_v33.out` was lost with /tmp.

## Pattern

This is the 3rd sudden shutdown the user saw, and each happened during Ultralytics YOLO training in the vision container:
* det_v3_s, 2026-11-27 ("power loss" at epoch 104);
* overnight_1127 block d, 2026-11-28 02:36-02:42 UTC;
* det_v33_s today.

INC-20261129-01 also has an unclean reboot during det_v32_s training (2026-11-29, a freeze). Hours of Gazebo renders, fetch and VLN runs
had none.

Cause NOT established. A heat / power limit under sustained GPU + CPU training load is the likely explanation; the evidence is the
power-source flips and the hard-off with no crash path. There is no temperature or power trace.

## Side effect: git objects written empty

The commit made at about 13:41 UTC (97e4d53, not pushed) had its object files written EMPTY: 22 empty objects, and HEAD unreadable.
Repair:
1. Backup of `.git` (`~/projects/gurdy3_git_backup_20261201_135106`).
2. Empty objects removed; `main` reset to the pushed a0f71bd.
3. Index rebuilt; the same change re-committed from the intact working tree (dc6ea2b).
4. `git fsck --full` clean.

The untracked blind suites still match their recorded sha256 (v1 b9dc0c9d..., v2 9f95628a...), and both blind run folders have
frozen.json + brief.txt.

## Consequences

* v3.3 training is NOT resumed locally. It moves to Vast: `scripts/p9b_v33_vast.sh`. The rendered set stays on the laptop and is
  uploaded.
* Tonight's Gazebo queue (fix 6, then needed scans, then the fixes 7-11 check) was relaunched after the reboot.
