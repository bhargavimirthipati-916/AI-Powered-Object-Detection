"""Reserved for an optional local language / vision-language model.

Not used: the scene description is rule-based and evidence-grounded (see backend/vision/scene.py),
which is fast on CPU and cannot invent objects. A small local VLM could be added here later,
but its output would have to pass the same Safety Validation Agent.
"""
