"""Configuration via Pydantic Settings with SCKG_ env prefix."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Supply Chain KG configuration.

    All settings can be overridden via environment variables
    with the SCKG_ prefix, e.g. SCKG_NEO4J_URI.
    """

    neo4j_uri: str = "bolt://localhost:7688"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "password"
    neo4j_database: str = "neo4j"

    streamlit_port: int = 8508

    # Data generation parameters
    num_regions: int = 10
    num_suppliers: int = 80
    num_products: int = 50
    num_warehouses: int = 30
    num_dcs: int = 15
    num_stores: int = 200
    num_carriers: int = 30

    model_config = {"env_prefix": "SCKG_", "env_file": ".env"}


settings = Settings()
