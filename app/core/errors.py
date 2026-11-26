from flask import jsonify, render_template, request

from app.extensions import db


def register_error_handlers(app):
    @app.errorhandler(403)
    def forbidden_error(error):
        if request.accept_mimetypes.best == "application/json":
            return jsonify({"error": "Forbidden", "message": "Access denied"}), 403
        return render_template("errors/403.html", title="Access Denied"), 403

    @app.errorhandler(404)
    def not_found_error(error):
        if request.accept_mimetypes.best == "application/json":
            return jsonify({"error": "Not Found", "message": "Resource not found"}), 404
        return render_template("errors/404.html", title="Page Not Found"), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        if request.accept_mimetypes.best == "application/json":
            return jsonify({"error": "Internal Server Error"}), 500
        return render_template("errors/500.html", title="Server Error"), 500

    @app.errorhandler(413)
    def file_too_large_error(error):
        if request.accept_mimetypes.best == "application/json":
            return jsonify(
                {
                    "error": "Payload Too Large",
                    "message": "Uploaded file exceeds size limit",
                }
            ), 413
        return render_template("errors/403.html", title="File Too Large"), 413
