from django.templatetags.static import static


def sample_comparisons():
    return {
        "image": {
            "prompt": "An astronaut and a lunar rover on the Moon's rocky surface.",
            "outputs": {
                "sdxl-lightning": {
                    "images": [static("generator/demo/apollo-17-boulder.webp")],
                    "image_description": "Apollo 17 astronaut and rover beside a large boulder.",
                },
                "flux-pro": {
                    "images": [static("generator/demo/apollo-17-rover.webp")],
                    "image_description": "An Apollo 17 astronaut driving the lunar rover.",
                },
            },
        },
        "text": {
            "prompt": "Explain why the Moon shines and changes shape over a month. Answer in two sentences.",
            "outputs": {
                "gpt-5-mini": {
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
    }
