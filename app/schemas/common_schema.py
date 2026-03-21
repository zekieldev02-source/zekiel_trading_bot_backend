from pydantic import BaseModel, ConfigDict


class OrmBaseSchema(BaseModel):
    """Base class for all response schemas. Enables ORM mode for SQLAlchemy model conversion."""

    model_config = ConfigDict(from_attributes=True)
