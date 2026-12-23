"""Общие утилиты: выбор устройства и подготовка data.yaml."""
from pathlib import Path

import yaml


def pick_device(requested: str = "auto"):
    if requested != "auto":
        return requested
    import torch
    if torch.cuda.is_available():
        return 0
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def resolve_data(data_yaml: str, out_dir: str = "runs/_cfg") -> str:
    """Подставляет в data.yaml актуальный абсолютный путь.

    Конвертер пишет путь той машины, где он запускался. Если датасет потом
    перенесли (Kaggle, Docker), путь ломается. Здесь `path` = папка, где лежит yaml.
    """
    src = Path(data_yaml).resolve()
    cfg = yaml.safe_load(src.read_text())
    cfg["path"] = str(src.parent)
    dst = Path(out_dir)
    dst.mkdir(parents=True, exist_ok=True)
    dst = dst / f"resolved_{src.stem}.yaml"
    dst.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True))
    return str(dst)
