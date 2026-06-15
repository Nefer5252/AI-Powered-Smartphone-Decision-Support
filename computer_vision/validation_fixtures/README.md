# Validation Fixtures

`oneplus_13_generated.png` is a project-created synthetic validation image generated
on June 14, 2026 with OpenAI's built-in image generation tool. No third-party source
image was supplied or copied.

Generation prompt:

> Photorealistic product validation image of a OnePlus 13 smartphone, rear three-quarter
> view, white/silver finish, distinctive large circular black camera module, centered on
> a plain light gray studio background, full device visible, soft even lighting, no hands,
> no packaging, no extra objects, no text overlays.

Manual fixture label: `oneplus_13`.

The semantic integration tests require each checked-in ONNX model to identify this
fixture with confidence of at least `0.75`. This is a narrow regression fixture, not
a measurement or claim of real-world identification accuracy.

Neutral-image validation requires every model to return no match. Model 1 uses a
conservative `0.975` decision threshold because a flat gray image produced a `0.962`
false-positive score during the June 14, 2026 audit.
