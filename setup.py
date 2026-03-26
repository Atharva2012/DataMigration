from setuptools import setup, find_packages

setup(
    name="lakehouse",
    version="0.1.0",
    description="Legacy warehouse → Databricks Delta Lake migration pipeline",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "pyyaml>=6.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0",
            "pytest-cov",
            "pyspark>=3.4",
            "delta-spark>=2.4",
            "ruff",
        ]
    },
)
