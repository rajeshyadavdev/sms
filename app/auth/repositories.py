from app.auth.models import User
from app.core.base_repository import BaseRepository


class UserRepository(BaseRepository):
    model = User

    @classmethod
    def get_by_email(cls, email: str):
        return User.query.filter_by(email=email.strip().lower()).first()

    @classmethod
    def get_by_username(cls, username: str):
        return User.query.filter_by(username=username.strip()).first()

    @classmethod
    def get_by_role(cls, role=None):
        query = User.query.order_by(User.created_at.desc())
        if role is not None:
            query = query.filter_by(role=role)
        return query.all()
