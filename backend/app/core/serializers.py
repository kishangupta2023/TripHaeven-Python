from datetime import datetime
from typing import Any
from bson import ObjectId


def id_filter(value: str) -> dict[str, Any]:
    """Match a MongoDB document whether its _id was stored as ObjectId or string."""
    if ObjectId.is_valid(value):
        return {"$in": [value, ObjectId(value)]}
    return value


def field_filter(value: str) -> Any:
    """Match a reference field stored as either string or ObjectId."""
    if ObjectId.is_valid(value):
        return {"$in": [value, ObjectId(value)]}
    return value


def serialize_doc(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert MongoDB ObjectIds and datetimes into JSON-serializable values."""
    if doc is None:
        return None
    result: dict[str, Any] = {}
    for key, val in doc.items():
        if isinstance(val, ObjectId):
            result[key] = str(val)
        elif isinstance(val, datetime):
            result[key] = val.isoformat()
        elif isinstance(val, dict):
            result[key] = serialize_doc(val)
        elif isinstance(val, list):
            result[key] = [
                serialize_doc(item) if isinstance(item, dict)
                else str(item) if isinstance(item, ObjectId)
                else item.isoformat() if isinstance(item, datetime)
                else item
                for item in val
            ]
        else:
            result[key] = val
    return result
