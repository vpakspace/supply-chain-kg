"""Static seed data for supply-chain knowledge graph generation."""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Regions (10): US regions + Mexico + Canada
# ---------------------------------------------------------------------------

REGIONS: list[dict] = [
    {"name": "Northeast US", "country": "US", "risk_level": "low", "climate": "continental", "latitude": 40.71, "longitude": -74.01},
    {"name": "Southeast US", "country": "US", "risk_level": "medium", "climate": "subtropical", "latitude": 33.75, "longitude": -84.39},
    {"name": "Midwest US", "country": "US", "risk_level": "low", "climate": "continental", "latitude": 41.88, "longitude": -87.63},
    {"name": "Southwest US", "country": "US", "risk_level": "medium", "climate": "arid", "latitude": 33.45, "longitude": -112.07},
    {"name": "West Coast US", "country": "US", "risk_level": "medium", "climate": "mediterranean", "latitude": 34.05, "longitude": -118.24},
    {"name": "Pacific Northwest US", "country": "US", "risk_level": "low", "climate": "oceanic", "latitude": 47.61, "longitude": -122.33},
    {"name": "Mountain US", "country": "US", "risk_level": "low", "climate": "alpine", "latitude": 39.74, "longitude": -104.99},
    {"name": "Great Plains US", "country": "US", "risk_level": "medium", "climate": "semi-arid", "latitude": 39.10, "longitude": -94.58},
    {"name": "Central Mexico", "country": "Mexico", "risk_level": "high", "climate": "tropical", "latitude": 19.43, "longitude": -99.13},
    {"name": "Southern Canada", "country": "Canada", "risk_level": "low", "climate": "continental", "latitude": 43.65, "longitude": -79.38},
]

# ---------------------------------------------------------------------------
# Product categories: 5 categories x 10 products each
# ---------------------------------------------------------------------------

PRODUCT_CATEGORIES: dict[str, list[str]] = {
    "produce": [
        "Organic Apples", "Romaine Lettuce", "Vine Tomatoes", "Baby Spinach",
        "Bananas", "Strawberries", "Bell Peppers", "Avocados",
        "Carrots", "Broccoli",
    ],
    "dairy": [
        "Whole Milk", "Greek Yogurt", "Cheddar Cheese", "Butter",
        "Cream Cheese", "Sour Cream", "Heavy Cream", "Mozzarella",
        "Cottage Cheese", "Almond Milk",
    ],
    "meat": [
        "Ground Beef", "Chicken Breast", "Pork Tenderloin", "Turkey Breast",
        "Bacon", "Salmon Fillet", "Lamb Chops", "Italian Sausage",
        "Shrimp", "Ribeye Steak",
    ],
    "frozen": [
        "Frozen Pizza", "Ice Cream Vanilla", "Frozen Vegetables Mix", "Fish Sticks",
        "Frozen Berries", "Chicken Nuggets", "Frozen Waffles", "Pot Pies",
        "Frozen Burritos", "Ice Cream Sandwiches",
    ],
    "dry": [
        "White Rice", "Pasta Spaghetti", "All-Purpose Flour", "Granola Bars",
        "Canned Tomatoes", "Peanut Butter", "Cereal Oats", "Olive Oil",
        "Black Beans Canned", "Crackers",
    ],
}

# ---------------------------------------------------------------------------
# Simple type lists
# ---------------------------------------------------------------------------

CARRIER_TYPES: list[str] = ["truck", "rail", "ocean", "air"]

WAREHOUSE_TYPES: list[str] = ["raw_material", "distribution"]

STORE_SIZES: list[str] = ["small", "medium", "large"]
