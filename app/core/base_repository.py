from app.extensions import db


class BaseRepository:
    model = None

    @classmethod
    def get_by_id(cls, record_id):
        return db.session.get(cls.model, record_id)

    @classmethod
    def get_all(cls):
        return cls.model.query.all()

    @classmethod
    def add(cls, instance):
        db.session.add(instance)
        db.session.flush()
        return instance

    @classmethod
    def delete(cls, instance):
        db.session.delete(instance)
