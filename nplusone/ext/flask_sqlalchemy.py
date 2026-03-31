# -*- coding: utf-8 -*-

from flask import g
from flask import request

from nplusone.core import signals
from nplusone.core import listeners
from nplusone.core import notifiers
import nplusone.ext.sqlalchemy  # noqa


def get_worker():
    try:
        return request._get_current_object()
    except RuntimeError:
        return None


def setup_state():
    signals.get_worker = get_worker
setup_state()


class NPlusOne:
    def __init__(self, app=None):
        self.app = app
        if app is not None:
            self.init_app(app)

    def load_config(self, app):
        self.notifiers = notifiers.init(app.config)
        self.whitelist = [
            listeners.Rule(**item)
            for item in app.config.get('NPLUSONE_WHITELIST', [])
        ]

    def init_app(self, app):
        @app.before_request
        def connect():
            self.load_config(app)
            g.listeners = getattr(g, 'listeners', {})
            for name, listener_type in listeners.listeners.items():
                g.listeners[name] = listener_type(self)
                g.listeners[name].setup()

        @app.after_request
        def disconnect(response):
            for name in listeners.listeners.keys():
                listener = g.listeners.pop(name, None)
                if listener:
                    listener.teardown()
            return response

    def notify(self, message):
        if not message.match(self.whitelist):
            for notifier in self.notifiers:
                notifier.notify(message)

    def ignore(self, signal):
        return signals.ignore(getattr(signals, signal))
