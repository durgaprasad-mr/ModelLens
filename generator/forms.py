from django import forms


# Keys must exist in generator.catalog.MODEL_CATALOG as Replicate image models;
# the legacy form flow runs them through generate_model_images().
MODEL_CHOICES = [
    ("sdxl-lightning", "SDXL Lightning 4-Step"),
    ("flux-pro", "FLUX 1.1 Pro"),
    ("flux-schnell", "FLUX.1 Schnell"),
    ("recraft-v3", "Recraft V3"),
]


class GenerationForm(forms.Form):
    prompt = forms.CharField(
        label="Prompt",
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "Describe the scene, subject, style, and mood..."}),
        min_length=5,
        max_length=2000,
    )
    selected_models = forms.MultipleChoiceField(
        label="Models to compare",
        choices=MODEL_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        initial=["sdxl-lightning", "flux-pro", "flux-schnell"],
    )
    image_count = forms.IntegerField(
        label="Images per model",
        min_value=1,
        max_value=4,
        initial=3,
    )
