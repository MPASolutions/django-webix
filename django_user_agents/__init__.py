"""
Compatible replacement of django-user-agents 0.4.0 and user-agents 2.2.0, shipped with django-webix.

Both packages stopped in 2019 and 2020. This module keeps their import paths, names and results: the app
``django_user_agents``, ``django_user_agents.middleware.UserAgentMiddleware`` that sets a lazy
``request.user_agent``, ``django_user_agents.utils.get_user_agent`` and ``get_and_set_user_agent``, the
template filters of ``{% load user_agents %}``. The browser, operating system and device come from
ua-parser, the parser the original used, so ``is_mobile`` and the other properties give the same answers.

Do not install the original django-user-agents next to django-webix: both write the ``django_user_agents``
package and the last one installed wins. The system check ``django_user_agents.W001`` reports it.

The logic of ``parsers.UserAgent`` and of ``utils`` is ported from user-agents and django-user-agents,
Copyright (c) 2013 Selwin Ong, released under the MIT License:

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and
to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of
the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO
THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF
CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS
IN THE SOFTWARE.
"""
