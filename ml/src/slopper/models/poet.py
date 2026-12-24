import math

import torch
import torch.nn.functional as functional
from torch import nn

from slopper.models.poet_constants import INIT_STD, RESIDUAL_SCALE_FACTOR, PoetConfig

ROPE_PAIR: int = 2


class RMSNorm(nn.Module):
    def __init__(self, dim: int, eps: float) -> None:
        super().__init__()
        self.eps: float = eps
        self.weight: nn.Parameter = nn.Parameter(torch.ones(dim))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        scale: torch.Tensor = torch.rsqrt(x.float().pow(2).mean(-1, keepdim=True) + self.eps)
        return (x.float() * scale).type_as(x) * self.weight


def rope_frequencies(head_dim: int, max_seq_len: int, theta: float) -> torch.Tensor:
    exponents: torch.Tensor = torch.arange(0, head_dim, ROPE_PAIR).float() / head_dim
    inverse: torch.Tensor = 1.0 / (theta**exponents)
    angles: torch.Tensor = torch.outer(torch.arange(max_seq_len).float(), inverse)
    return torch.polar(torch.ones_like(angles), angles)


def apply_rope(x: torch.Tensor, frequencies: torch.Tensor) -> torch.Tensor:
    pairs: torch.Tensor = torch.view_as_complex(x.float().reshape(*x.shape[:-1], -1, ROPE_PAIR))
    rotated: torch.Tensor = pairs * frequencies[: x.shape[1]].unsqueeze(0).unsqueeze(2)
    return torch.view_as_real(rotated).flatten(-2).type_as(x)


class Attention(nn.Module):
    def __init__(self, config: PoetConfig) -> None:
        super().__init__()
        self.heads: int = config.heads
        self.head_dim: int = config.head_dim
        self.wq: nn.Linear = nn.Linear(config.dim, config.dim, bias=False)
        self.wk: nn.Linear = nn.Linear(config.dim, config.dim, bias=False)
        self.wv: nn.Linear = nn.Linear(config.dim, config.dim, bias=False)
        self.wo: nn.Linear = nn.Linear(config.dim, config.dim, bias=False)

    def forward(self, x: torch.Tensor, frequencies: torch.Tensor) -> torch.Tensor:
        batch: int = x.shape[0]
        length: int = x.shape[1]
        shape: tuple[int, int, int, int] = (batch, length, self.heads, self.head_dim)
        q: torch.Tensor = apply_rope(self.wq(x).view(shape), frequencies)
        k: torch.Tensor = apply_rope(self.wk(x).view(shape), frequencies)
        v: torch.Tensor = self.wv(x).view(shape)
        attended: torch.Tensor = functional.scaled_dot_product_attention(
            q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2), is_causal=True
        )
        return self.wo(attended.transpose(1, 2).reshape(batch, length, -1))


class FeedForward(nn.Module):
    def __init__(self, config: PoetConfig) -> None:
        super().__init__()
        self.w1: nn.Linear = nn.Linear(config.dim, config.ffn_dim, bias=False)
        self.w3: nn.Linear = nn.Linear(config.dim, config.ffn_dim, bias=False)
        self.w2: nn.Linear = nn.Linear(config.ffn_dim, config.dim, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.w2(functional.silu(self.w1(x)) * self.w3(x))


class Block(nn.Module):
    def __init__(self, config: PoetConfig) -> None:
        super().__init__()
        self.attention_norm: RMSNorm = RMSNorm(config.dim, config.norm_eps)
        self.attention: Attention = Attention(config)
        self.ffn_norm: RMSNorm = RMSNorm(config.dim, config.norm_eps)
        self.feed_forward: FeedForward = FeedForward(config)

    def forward(self, x: torch.Tensor, frequencies: torch.Tensor) -> torch.Tensor:
        x = x + self.attention(self.attention_norm(x), frequencies)
        return x + self.feed_forward(self.ffn_norm(x))


class Poet(nn.Module):
    def __init__(self, config: PoetConfig) -> None:
        super().__init__()
        self.config: PoetConfig = config
        self.embedding: nn.Embedding = nn.Embedding(config.vocab_size, config.dim)
        self.blocks: nn.ModuleList = nn.ModuleList(Block(config) for _ in range(config.layers))
        self.norm: RMSNorm = RMSNorm(config.dim, config.norm_eps)
        self.register_buffer(
            "frequencies",
            rope_frequencies(config.head_dim, config.max_seq_len, config.rope_theta),
            persistent=False,
        )
        self.apply(self.init_weights)
        residual_std: float = INIT_STD / math.sqrt(RESIDUAL_SCALE_FACTOR * config.layers)
        name: str
        parameter: nn.Parameter
        for name, parameter in self.named_parameters():
            if name.endswith("wo.weight") or name.endswith("w2.weight"):
                nn.init.normal_(parameter, mean=0.0, std=residual_std)

    @staticmethod
    def init_weights(module: nn.Module) -> None:
        if isinstance(module, (nn.Linear, nn.Embedding)):
            nn.init.normal_(module.weight, mean=0.0, std=INIT_STD)

    def forward(self, tokens: torch.Tensor) -> torch.Tensor:
        x: torch.Tensor = self.embedding(tokens)
        block: nn.Module
        for block in self.blocks:
            x = block(x, self.frequencies)
        return functional.linear(self.norm(x), self.embedding.weight)

    def parameter_count(self) -> int:
        return sum(parameter.numel() for parameter in self.parameters())

    @torch.no_grad()
    def generate(
        self,
        tokens: torch.Tensor,
        new_tokens: int,
        temperature: float,
        generator: torch.Generator | None = None,
    ) -> torch.Tensor:
        sequence: torch.Tensor = tokens
        _: int
        for _ in range(new_tokens):
            context: torch.Tensor = sequence[:, -self.config.max_seq_len :]
            logits: torch.Tensor = self(context)[:, -1, :].float()
            if temperature <= 0.0:
                chosen: torch.Tensor = logits.argmax(dim=-1, keepdim=True)
            else:
                probabilities: torch.Tensor = torch.softmax(logits / temperature, dim=-1)
                chosen = torch.multinomial(probabilities, 1, generator=generator)
            sequence = torch.cat([sequence, chosen], dim=1)
        return sequence
