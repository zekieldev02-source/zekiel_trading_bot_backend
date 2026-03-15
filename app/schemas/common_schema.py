from pydantic import BaseModel, ConfigDict


class OrmBaseSchema(BaseModel):
    """
    Base commune à tous les schemas de réponse.
    Active le mode ORM pour permettre la conversion depuis un model SQLAlchemy.
    """

    model_config = ConfigDict(from_attributes=True)
