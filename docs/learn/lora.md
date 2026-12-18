# LoRA in plain words

Code: `add_lora` in `trainer/train.py`.

## The idea

Training every weight of a model is slow and needs a lot of memory. LoRA freezes
the model and adds a small trainable correction to some of its layers.

A frozen weight matrix `W` becomes `W + scale * (B x A)`. `A` and `B` are thin
matrices. For a 1000 x 1000 layer and rank 16, `W` has 1,000,000 numbers, while
`A` and `B` together have 32,000.

`B` starts at zero, so a new adapter changes nothing until training begins.

## The settings

- **Rank:** how much the adapter can learn. Higher means more capacity and memory.
- **Alpha:** how strongly it is applied. The scale is `alpha / rank`.
- **Target modules:** which layers get an adapter. We use the attention layers.

## Why it suits this project

- It fits on a free GPU.
- A version is a small file, so keeping old ones for rollback is cheap.
- The base model is shared by every version.

## Interview question

**How do you know the base model was not changed?** A test compares every base
weight before and after a round and requires them to be identical.
