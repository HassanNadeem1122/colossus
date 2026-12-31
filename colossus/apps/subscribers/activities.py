from django.utils.html import format_html

from .constants import ActivityTypes

SUBSCRIBED_TEMPLATE = '''
<div class="jumbotron text-center mb-0">
    <i data-feather="user-plus" stroke-width="1" class="text-muted" height="64px" width="64px"></i>
    <h4>Subscribed to the List {}</h4>
    <p class="text-muted mb-0">on {}</p>
</div>'''

UNSUBSCRIBED_TEMPLATE = '<small class="text-muted">{}</small> <strong>Unsubscribed</strong>.'

UNSUBSCRIBED_CAMPAIGN_TEMPLATE = '''<small class="text-muted">{}</small>
                                    <strong>Unsubscribed</strong> via <a href="{}">{}</a>.'''

OPENED_TEMPLATE = '<small class="text-muted">{}</small> <strong>Opened</strong> the email <a href="{}">{}</a>.'

SENT_TEMPLATE = '<small class="text-muted">{}</small> <strong>Was sent</strong> the email <a href="{}">{}</a>.'

CLICKED_TEMPLATE = '''<small class="text-muted">{}</small> <strong>Clicked</strong>
                      <a href="{}">a link</a> in the email <a href="{}">{}</a>.'''

IMPORTED_TEMPLATE = '<small class="text-muted">{}</small> <strong>Imported</strong> to the List {}'

CLEANED_TEMPLATE = '<small class="text-muted">{}</small> <strong>Cleaned</strong> from the List.'


def render_unsubscribe_activity(activity):
    if activity.campaign is not None:
        return format_html(
            UNSUBSCRIBED_CAMPAIGN_TEMPLATE,
            activity.get_formatted_date(),
            activity.campaign.get_absolute_url(),
            activity.campaign.name
        )
    else:
        return format_html(UNSUBSCRIBED_TEMPLATE, activity.get_formatted_date())


def render_activity(activity):
    """
    This module is responsible for defining the templates and the rendering
    functions for the Subscriber's activities regarding their interaction with the
    mailing list and emails.

    Maybe not the winner of the best-engineering-solution-award, but that is what
    we have for the time being.

    New keys are added to the `renderers` dict as needed. The key should
    be the same string as defined on `Activity.activity_type` field. The value of
    the dict is an anonymous function (lambda function) that takes an Activity
    instance as argument (defined as `a`) and use its attributes and methods to
    format the pre-defined string templates (e.g., `SUBSCRIBED_TEMPLATE` or
    `UNSUBSCRIBED_TEMPLATE`).

    The `html` output is used in the template to list the latest activities of the
    subscriber.
    """
    renderers = {
        ActivityTypes.SUBSCRIBED: lambda a: format_html(
            SUBSCRIBED_TEMPLATE,
            a.subscriber.mailing_list.name,
            a.get_formatted_date()
        ),
        ActivityTypes.UNSUBSCRIBED: render_unsubscribe_activity,
        ActivityTypes.SENT: lambda a: format_html(
            SENT_TEMPLATE,
            a.get_formatted_date(),
            a.email.campaign.get_absolute_url(),
            a.email.campaign.name
        ),
        ActivityTypes.OPENED: lambda a: format_html(
            OPENED_TEMPLATE,
            a.get_formatted_date(),
            a.email.campaign.get_absolute_url(),
            a.email.campaign.name
        ),
        ActivityTypes.CLICKED: lambda a: format_html(
            CLICKED_TEMPLATE,
            a.get_formatted_date(),
            a.link.url,
            a.link.email.campaign.get_absolute_url(),
            a.link.email.campaign.name
        ),
        ActivityTypes.IMPORTED: lambda a: format_html(
            IMPORTED_TEMPLATE,
            a.get_formatted_date(),
            a.subscriber.mailing_list.name,
        ),
        ActivityTypes.CLEANED: lambda a: format_html(CLEANED_TEMPLATE, a.get_formatted_date())
    }
    renderer = renderers[activity.activity_type]
    html = renderer(activity)
    return html
