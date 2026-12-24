import math

import torch
from torch import nn

from slopper.models.poet import Poet
from slopper.tokenizer.codec import SlopperTokenizer
from slopper.train.events import Event
from slopper.train.train_constants import DEVICE, RATIO_DECIMALS

ATTENTION_PREFIX: str = "attention."
FEED_FORWARD_PREFIX: str = "feed_forward."


def sample_event(
    model: Poet,
    tokenizer: SlopperTokenizer,
    prompt: list[int],
    new_tokens: int,
    temperature: float,
    seed: int,
) -> Event:
    generator: torch.Generator = torch.Generator(device=DEVICE).manual_seed(seed)
    start: torch.Tensor = torch.tensor([prompt], device=DEVICE)
    was_training: bool = model.training
    model.eval()
    produced: torch.Tensor = model.generate(start, new_tokens, temperature, generator)
    model.train(was_training)
    prompt_text: str = tokenizer.decode(prompt)
    full_text: str = tokenizer.decode(produced[0].tolist())
    return {"prompt": prompt_text, "text": full_text[len(prompt_text) :]}


@torch.no_grad()
def guess_event(model: Poet, tokenizer: SlopperTokenizer, context: list[int], top_k: int) -> Event:
    was_training: bool = model.training
    model.eval()
    logits: torch.Tensor = model(torch.tensor([context], device=DEVICE))[0, -1].float()
    model.train(was_training)
    probabilities: torch.Tensor = torch.softmax(logits, dim=-1)
    values: torch.Tensor
    indices: torch.Tensor
    values, indices = probabilities.topk(top_k)
    top: list[list[object]] = [
        [tokenizer.decode([index]), round(value, RATIO_DECIMALS)] for value, index in zip(values.tolist(), indices.tolist())
    ]
    return {"context": tokenizer.decode(context), "top": top}


def group_norm(parameters: list[torch.Tensor]) -> float:
    return math.sqrt(sum(float(parameter.detach().float().pow(2).sum()) for parameter in parameters))


def block_groups(model: Poet) -> list[tuple[list[nn.Parameter], list[nn.Parameter]]]:
    groups: list[tuple[list[nn.Parameter], list[nn.Parameter]]] = []
    block: nn.Module
    for block in model.blocks:
        attention: list[nn.Parameter] = [p for n, p in block.named_parameters() if n.startswith(ATTENTION_PREFIX)]
        feed_forward: list[nn.Parameter] = [p for n, p in block.named_parameters() if n.startswith(FEED_FORWARD_PREFIX)]
        groups.append((attention, feed_forward))
    return groups


def snapshot(model: Poet) -> list[torch.Tensor]:
    return [parameter.detach().clone() for parameter in model.parameters()]


def weights_event(model: Poet, before: list[torch.Tensor], gradient_norm: float) -> Event:
    changes: list[torch.Tensor] = [after.detach() - old for after, old in zip(model.parameters(), before)]
    update_ratio: float = group_norm(changes) / max(group_norm(before), 1e-12)
    layers: list[dict[str, float]] = [
        {"attention": round(group_norm(attention), 3), "feed_forward": round(group_norm(feed_forward), 3)}
        for attention, feed_forward in block_groups(model)
    ]
    return {
        "embedding": round(group_norm([model.embedding.weight]), 3),
        "layers": layers,
        "gradient_norm": round(gradient_norm, RATIO_DECIMALS),
        "update_ratio": round(update_ratio, RATIO_DECIMALS),
    }
