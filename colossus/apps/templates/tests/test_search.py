from django.urls import reverse

from colossus.apps.templates.tests.factories import EmailTemplateFactory
from colossus.test.testcases import AuthenticatedTestCase


class EmailTemplateSearchTests(AuthenticatedTestCase):
    def test_search(self):
        EmailTemplateFactory(name='Spring sale')
        EmailTemplateFactory(name='Winter news')
        response = self.client.get(reverse('templates:emailtemplates'), {'q': 'spring'})
        self.assertContains(response, 'Spring sale')
        self.assertNotContains(response, 'Winter news')
        self.assertEqual(response.context['query'], 'spring')
