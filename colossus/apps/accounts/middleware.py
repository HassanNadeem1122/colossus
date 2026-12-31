from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.utils import timezone


class UserTimezoneMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            try:
                timezone.activate(ZoneInfo(request.user.timezone))
            except (ZoneInfoNotFoundError, ValueError):  # ValueError: the name is empty
                timezone.deactivate()
        else:
            timezone.deactivate()

        response = self.get_response(request)
        return response
