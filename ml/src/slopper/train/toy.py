import math
from pathlib import Path
from typing import Final

import torch
from torch import nn
from torch.utils.tensorboard import SummaryWriter

SEED: Final[int] = 1234
DEVICE: Final[str] = "cuda"

SAMPLE_COUNT: Final[int] = 10_000
BATCH_SIZE: Final[int] = 256
HIDDEN_SIZE: Final[int] = 64
INPUT_RANGE: Final[float] = 2.0 * math.pi
INPUT_FEATURES: Final[int] = 1
OUTPUT_FEATURES: Final[int] = 1

LEARNING_RATE: Final[float] = 1e-3
TRAIN_STEPS: Final[int] = 2_000
LOG_EVERY_STEPS: Final[int] = 50

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[4]
RUNS_DIR: Final[Path] = REPO_ROOT / "artifacts" / "runs" / "toy"
CHECKPOINT_PATH: Final[Path] = REPO_ROOT / "artifacts" / "checkpoints" / "toy.pt"


def make_dataset(sample_count: int, device: str) -> tuple[torch.Tensor, torch.Tensor]:
    inputs: torch.Tensor = torch.rand(sample_count, 1, device=device) * INPUT_RANGE
    targets: torch.Tensor = torch.sin(inputs)
    return inputs, targets


def build_model(hidden_size: int) -> nn.Module:
    model: nn.Module = nn.Sequential(
        nn.Linear(INPUT_FEATURES, hidden_size),
        nn.GELU(),
        nn.Linear(hidden_size, hidden_size),
        nn.GELU(),
        nn.Linear(hidden_size, OUTPUT_FEATURES),
    )
    return model

def train(model: nn.Module, inputs: torch.Tensor, targets: torch.Tensor, writer: SummaryWriter) -> None:
    optimizer: torch.optim.Optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE)
    loss_function: nn.Module = nn.MSELoss()
    model.train()

    step: int
    for step in range(TRAIN_STEPS):
        batch_indices: torch.Tensor = torch.randint(0, inputs.shape[0], (BATCH_SIZE,), device=inputs.device)
        batch_inputs: torch.Tensor = inputs[batch_indices]
        batch_targets: torch.Tensor = targets[batch_indices]

        with torch.autocast(device_type=DEVICE, dtype=torch.bfloat16):
            predictions: torch.Tensor = model(batch_inputs)
            loss: torch.Tensor = loss_function(predictions, batch_targets)

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

        if step % LOG_EVERY_STEPS == 0:
            loss_value: float = loss.item()
            writer.add_scalar("loss/train", loss_value, step)
            print(step, loss_value)


def main() -> None:
    torch.manual_seed(SEED)
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    CHECKPOINT_PATH.parent.mkdir(parents=True, exist_ok=True)

    inputs: torch.Tensor
    targets: torch.Tensor
    inputs, targets = make_dataset(SAMPLE_COUNT, DEVICE)
    model: nn.Module = build_model(HIDDEN_SIZE).to(DEVICE)

    with SummaryWriter(log_dir=RUNS_DIR) as writer:
        train(model, inputs, targets, writer)

    torch.save(model.state_dict(), CHECKPOINT_PATH)
    print(f"Checkpoint saved: {CHECKPOINT_PATH}")

if __name__ == "__main__":
    main()