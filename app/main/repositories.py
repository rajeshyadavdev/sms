from app.core.base_repository import BaseRepository
from app.main.models import Notice, Notification


class NoticeRepository(BaseRepository):
    model = Notice

    @classmethod
    def get_ordered_all(cls, limit=None):
        query = Notice.query.order_by(Notice.is_pinned.desc(), Notice.created_at.desc())
        if limit:
            query = query.limit(limit)
        return query.all()


class NotificationRepository(BaseRepository):
    model = Notification

    @classmethod
    def get_for_user(cls, user_id: int):
        return (
            Notification.query.filter_by(user_id=user_id)
            .order_by(Notification.created_at.desc())
            .all()
        )

    @classmethod
    def count_unread(cls, user_id: int) -> int:
        return Notification.query.filter_by(user_id=user_id, is_read=False).count()

    @classmethod
    def mark_all_read(cls, user_id: int) -> int:
        return Notification.query.filter_by(user_id=user_id, is_read=False).update(
            {"is_read": True}
        )
