"""Resume an Ultralytics training run from last.pt with a different number of dataloader workers.

Ultralytics 8.3.40 BaseTrainer.check_resume restores ALL args from the checkpoint and only lets imgsz / batch / device /
close_mosaic be overridden, so `YOLO(last).train(resume=True, workers=2)` silently keeps the old workers. This wraps
check_resume and re-applies `workers` afterwards (before the dataloaders are built). Added 2026-11-29 (INC-20261129-01:
the machine froze during training; fewer workers = less RAM / CPU while the cause is open).

  python3 vision/resume_train.py --last vision/runs/NAME/weights/last.pt --workers 2
"""
import argparse


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--last", required=True)
    ap.add_argument("--workers", type=int, required=True)
    a = ap.parse_args()
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from train_guard import refuse_on_laptop          # CLAUDE.md rule 10: no YOLO training on the laptop
    refuse_on_laptop()
    from ultralytics import YOLO
    from ultralytics.engine.trainer import BaseTrainer

    orig = BaseTrainer.check_resume

    def check_resume(self, overrides):
        orig(self, overrides)
        if self.resume:
            self.args.workers = a.workers
            print(f"resume_train: workers forced to {a.workers}", flush=True)

    BaseTrainer.check_resume = check_resume
    YOLO(a.last).train(resume=True)


if __name__ == "__main__":
    main()
