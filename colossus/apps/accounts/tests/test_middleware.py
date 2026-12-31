from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory
from django.utils import timezone

from colossus.apps.accounts.middleware import UserTimezoneMiddleware
from colossus.apps.accounts.models import User
from colossus.test.testcases import TestCase


class UserTimezoneMiddlewareTests(TestCase):
    def zone(self, user):
        request = RequestFactory().get('/')
        request.user = user
        return UserTimezoneMiddleware(lambda request: timezone.get_current_timezone_name())(request)

    def tearDown(self):
        timezone.deactivate()

    def test_a_visitor_does_not_get_the_last_users_zone(self):
        self.assertEqual(self.zone(User(timezone='Asia/Karachi')), 'Asia/Karachi')
        self.assertEqual(self.zone(AnonymousUser()), 'UTC')

    def test_a_user_with_an_unknown_zone(self):
        self.zone(User(timezone='Asia/Karachi'))
        self.assertEqual(self.zone(User(timezone='Nowhere/Land')), 'UTC')
