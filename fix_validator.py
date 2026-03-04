orig = open("src/validator.py").read()
target = '        base_url = base_url or os.environ.get("OPENAI_BASE_URL", "https://api.z.ai/api/coding/paas/v4")'
with open("src/validator.py", "w") as f:
    f.write(orig.replace(target, '        base_url = base_url or "https://api.z.ai/api/coding/paas/v4"'))
