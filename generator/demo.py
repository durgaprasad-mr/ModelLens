from django.templatetags.static import static


def sample_comparisons():
    apollo_boulder = static("generator/demo/apollo-17-boulder.webp")
    return {
        "image": {
            "prompt": "An astronaut and a lunar rover on the Moon's rocky surface.",
            "outputs": {
                "sdxl-lightning": {
                    "images": [apollo_boulder],
                    "image_description": "Apollo 17 astronaut and rover beside a large boulder.",
                },
                "flux-pro": {
                    "images": [static("generator/demo/apollo-17-rover.webp")],
                    "image_description": "An Apollo 17 astronaut driving the lunar rover.",
                },
                "nano-banana-2-1": {
                    "images": [static("generator/demo/apollo-17-shorty.webp")],
                    "image_description": "Apollo 17 astronaut Harrison Schmitt beside the rover near Shorty Crater.",
                },
                "gpt-image-2": {
                    "images": [static("generator/demo/apollo-15-rover.webp")],
                    "image_description": "Apollo 15 astronaut David Scott in the lunar rover.",
                },
            },
        },
        "text": {
            "prompt": "Explain why the Moon shines and changes shape over a month. Answer in two sentences.",
            "outputs": {
                "gpt-4-1-mini": {
                    "text": "The Moon shines because its surface reflects sunlight. As it orbits Earth, we see different fractions of its sunlit side, which creates the phases.",
                },
                "claude-haiku": {
                    "text": "Think of the Moon as a ball lit by a lamp on one side. The Sun is the lamp, and as the Moon moves around Earth, our view of that bright half changes.",
                },
                "gemini-flash": {
                    "text": "Sunlight bounces off the Moon, giving it its glow. The Moon appears to change shape because we see its lit side from a changing angle as it travels around Earth.",
                },
                "deepseek-flash": {
                    "text": "The Moon reflects light from the Sun. Over roughly a month, its movement around Earth changes how much of the illuminated half is visible to us.",
                },
            },
        },
        "vision": {
            "prompt": "Describe the objects in this photo and how the lighting affects the scene.",
            "source_image": apollo_boulder,
            "outputs": {
                "claude-haiku": {
                    "text": "A lunar rover sits in the foreground. An astronaut stands beside a much larger boulder. The bright ground, black sky, and hard-edged shadows make the sunlight look direct.",
                },
                "gemini-flash": {
                    "text": "The rover and astronaut give a sense of scale to the tall boulder. Sunlit rocks stand out sharply against deep shadows and a nearly black sky.",
                },
                "gpt-4-1-mini": {
                    "text": "The foreground includes a rover with a dish and wire wheels. Behind it are an astronaut and a large boulder. Strong directional light reveals texture in the gray surface.",
                },
                "deepseek-flash": {
                    "text": "The photo shows a rover, a person in a spacesuit, and a split boulder. Bright surfaces and dark shadows create high contrast across the rocky terrain.",
                },
            },
        },
    }
