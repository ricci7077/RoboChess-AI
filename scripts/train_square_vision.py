"""Addestra ed esporta un classificatore a 13 classi con dati pubblici e render locali."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

import chess
import cv2
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset, WeightedRandomSampler

from robochess.geometry import MotionProfile
from robochess.neural_vision import SQUARE_CLASSES, SQUARE_SIZE, square_images
from robochess.virtual_camera import VirtualCamera, VirtualCameraSettings
from robochess.vision import Calibration


COLORS = {"white": str.upper, "black": str.lower}
PIECES = dict(zip(("pawn", "knight", "bishop", "rook", "queen", "king"), "pnbrqk"))


def dataset_arrays(path: Path, split: str) -> tuple[np.ndarray, np.ndarray]:
    pictures, labels = [], []
    with ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if not name.startswith(f"{split}/") or not name.endswith(".png"):
                continue
            category = name.split("/")[1]
            if category == "empty":
                label = "."
            else:
                color, piece = category.split("_")
                label = COLORS[color](PIECES[piece])
            frame = cv2.imdecode(np.frombuffer(archive.read(name), dtype=np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                raise ValueError(f"Immagine non leggibile: {name}")
            rgb = cv2.resize(frame, (SQUARE_SIZE, SQUARE_SIZE), interpolation=cv2.INTER_AREA)[:, :, ::-1]
            pictures.append(rgb)
            labels.append(SQUARE_CLASSES.index(label))
    if not labels or len(set(labels)) != len(SQUARE_CLASSES):
        raise ValueError(f"Dataset incompleto per lo split {split}.")
    return np.stack(pictures), np.asarray(labels, dtype=np.int64)


def synthetic_arrays(*, validation: bool) -> tuple[np.ndarray, np.ndarray]:
    pictures, labels = [], []
    rng = np.random.default_rng(2718 if validation else 31415)
    profile = MotionProfile()
    poses = ((570, -115, 55, .37), (760, 80, -170, .54)) if validation else (
        (540, 0, -85, .1), (610, 120, 20, .42), (710, -90, -30, .75), (630, 30, 145, .23),
    )
    for altitude, dx, dy, wood in poses:
        camera = VirtualCamera(profile, VirtualCameraSettings(
            width=704, height=576, altitude=altitude, x_offset=dx, y_offset=dy, diagonal_fov=50,
            glare=.10 if validation else .04, shadow=.1, wood=wood,
        ))
        for _ in range(4 if validation else 6):
            position = {}
            order = rng.permutation(64)[:36]
            for index, square in enumerate(order):
                code = 1+(index % 12)
                position[int(square)] = chess.Piece.from_symbol(SQUARE_CLASSES[code])
            scene = camera.render({chess.square_name(square): piece for square, piece in position.items()})
            calibration = Calibration.from_corners(scene, camera.corners)
            pictures.append(square_images(scene, calibration))
            labels.extend(SQUARE_CLASSES.index(position[square].symbol()) if square in position else 0
                          for square in chess.SQUARES)
    return np.concatenate(pictures), np.asarray(labels, dtype=np.int64)


def network() -> nn.Sequential:
    layers = []
    for source, target in ((3, 24), (24, 40), (40, 64)):
        layers.extend((nn.Conv2d(source, target, 3, stride=2, padding=1, bias=False),
                       nn.BatchNorm2d(target), nn.ReLU()))
    return nn.Sequential(*layers, nn.AdaptiveAvgPool2d((2, 2)), nn.Flatten(), nn.Linear(256, 13))


def tensor_set(images: np.ndarray, labels: np.ndarray) -> TensorDataset:
    return TensorDataset(torch.from_numpy(images).permute(0, 3, 1, 2), torch.from_numpy(labels))


def confusion(model: nn.Module, images: np.ndarray, labels: np.ndarray) -> list[list[int]]:
    counts = np.zeros((13, 13), dtype=np.int64)
    model.eval()
    with torch.inference_mode():
        for batch, actual in DataLoader(tensor_set(images, labels), batch_size=128):
            predicted = model(batch.float()/255).argmax(dim=1).numpy()
            np.add.at(counts, (actual.numpy(), predicted), 1)
    return counts.tolist()


def train(dataset: Path, output: Path, epochs: int) -> dict:
    torch.manual_seed(81)
    torch.set_num_threads(3)
    public_images, public_labels = dataset_arrays(dataset, "train")
    test_images, test_labels = dataset_arrays(dataset, "valid")
    rendered, rendered_labels = synthetic_arrays(validation=False)
    validation_images, validation_labels = synthetic_arrays(validation=True)
    images = np.concatenate((public_images, rendered))
    targets = np.concatenate((public_labels, rendered_labels))
    # Riduce lo sbilanciamento senza riusare immagini dello split reale di test.
    counts = np.bincount(targets, minlength=13)
    priors = np.array([.34, *([.66/12]*12)])
    sampler = WeightedRandomSampler((priors/counts)[targets], len(targets), replacement=True)
    loader = DataLoader(tensor_set(images, targets), batch_size=96, sampler=sampler)
    model = network()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.002)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, epochs)
    loss_fn = nn.CrossEntropyLoss(label_smoothing=.03)
    progress = []
    started = perf_counter()
    for epoch in range(epochs):
        model.train()
        loss_sum = 0.
        for batch, actual in loader:
            pixels = batch.float()/255
            pixels = torch.rot90(pixels, int(torch.randint(0, 4, ()).item()), (2, 3))
            brightness = torch.rand(len(pixels), 1, 1, 1)*.32+.84
            tint = (torch.rand(len(pixels), 3, 1, 1)-.5)*.16
            pixels = (pixels*brightness+tint).clamp(0., 1.)
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(pixels), actual)
            loss.backward()
            optimizer.step()
            loss_sum += float(loss.detach())
        scheduler.step()
        accurate = int(np.trace(confusion(model, validation_images, validation_labels)))
        event = {"epoca": epoch+1, "loss": loss_sum/len(loader), "validate_esatte": accurate}
        progress.append(event)
        print(event, flush=True)
    test_confusion = confusion(model, test_images, test_labels)
    model.eval()
    output.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(model, torch.zeros(1, 3, SQUARE_SIZE, SQUARE_SIZE), str(output),
                      input_names=["rgb"], output_names=["logits"],
                      dynamic_axes={"rgb": {0: "batch"}, "logits": {0: "batch"}}, opset_version=17,
                      dynamo=False)
    return {
        "fonte": "Pablo Tomas Campos, chess pieces dataset, Zenodo 6656212, CC BY 4.0",
        "classi": list(SQUARE_CLASSES), "dimensione": SQUARE_SIZE, "seed": 81, "progressione": progress,
        "train_pubblico": len(public_labels), "train_sintetico": len(rendered_labels),
        "validazione_sintetica": len(validation_labels), "test_reale": len(test_labels),
        "test_reale_per_classe": dict(Counter(SQUARE_CLASSES[label] for label in test_labels)),
        "test_reale_esatte": int(np.trace(test_confusion)), "test_matrice_confusione": test_confusion,
        "test_sintetico_esatte": int(np.trace(confusion(model, validation_images, validation_labels))),
        "secondi_train_export": perf_counter()-started, "sha256": sha256(output.read_bytes()).hexdigest(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.epochs <= 100:
        parser.error("Il numero di epoche deve essere fra 1 e 100.")
    report = train(args.dataset, args.output, args.epochs)
    args.output.with_suffix(".json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")
    print(f"Test reale: {report['test_reale_esatte']}/{report['test_reale']}.", flush=True)


if __name__ == "__main__":
    main()
