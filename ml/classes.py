"""
The v1 class list. Index i is disease id i in data/knowledge_base/diseases.json.

Changing this list means changing diseases.json and retraining.
"""

CLASSES = [
    "rice_blast",
    "rice_bacterial_leaf_blight",
    "rice_brown_spot",
    "rice_sheath_blight",
    "rice_tungro",
    "rice_healthy",
    "wheat_yellow_rust",
    "wheat_brown_rust",
    "wheat_healthy",
    "potato_early_blight",
    "potato_late_blight",
    "potato_healthy",
]

CLASS_IDS = {slug: i for i, slug in enumerate(CLASSES)}
