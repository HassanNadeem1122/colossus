# Third-party notices

Colossus is published under the [MIT license](LICENSE). This repository also contains files by other people. They keep their own licenses, which are collected here.

Python packages aren't in the repository. `pip` installs them from the lists in [`requirements`](requirements), and each one comes with its license.

## Browser libraries

They are in [`colossus/static/vendor`](colossus/static/vendor).

| Library | Version | Folder or file | License |
|---|---|---|---|
| [Ace](https://github.com/ajaxorg/ace) | 1.3.3 | [`ace`](colossus/static/vendor/ace) | BSD 3-Clause |
| [Are You Sure](https://github.com/codedance/jquery.AreYouSure) | 1.9.0 | [`jquery.are-you-sure.js`](colossus/static/vendor/jquery.are-you-sure.js) | MIT or GPL 2, used here under MIT |
| [Bootstrap](https://github.com/twbs/bootstrap) | 4.2.1 | [`bootstrap-4.2.1`](colossus/static/vendor/bootstrap-4.2.1) | MIT |
| [Chart.js](https://github.com/chartjs/Chart.js) | 2.7.2 | [`Chart.js`](colossus/static/vendor/Chart.js) | MIT |
| [Feather](https://github.com/feathericons/feather) | 4.7.3 | [`feather-icons-4.7.3`](colossus/static/vendor/feather-icons-4.7.3) | MIT |
| [flag-icon-css](https://github.com/lipis/flag-icons) | not recorded | [`flag-icon`](colossus/static/vendor/flag-icon) | MIT |
| [Font Awesome Free](https://fontawesome.com/license/free) | 5.1.0 | [`fontawesome-free-5.1.0-web`](colossus/static/vendor/fontawesome-free-5.1.0-web) | CC BY 4.0 for the icons, SIL OFL 1.1 for the fonts, MIT for the code |
| [jQuery](https://github.com/jquery/jquery) | 3.3.1 | [`jquery-3.3.1.min.js`](colossus/static/vendor/jquery-3.3.1.min.js) | MIT |
| [Moment.js](https://github.com/moment/moment) | 2.22.2 | [`moment`](colossus/static/vendor/moment) | MIT |
| [Popper.js](https://github.com/floating-ui/floating-ui) | 1.14.6 | [`popper.js-1.14.6`](colossus/static/vendor/popper.js-1.14.6) | MIT |
| [Select2](https://github.com/select2/select2) | 4.0.5 | [`select2-4.0.5`](colossus/static/vendor/select2-4.0.5) | MIT |
| [Tempus Dominus](https://github.com/tempusdominus/bootstrap-4) | 5.0.0 | [`tempusdominus`](colossus/static/vendor/tempusdominus) | MIT |
| [TinyMCE](https://github.com/tinymce/tinymce) | 4.7.13 | [`tinymce`](colossus/static/vendor/tinymce) | LGPL 2.1 |

## Location data

`bin/GeoLite2` has two databases from 2018.

This product includes GeoLite2 data created by MaxMind, available from <https://www.maxmind.com>.

The databases are licensed under [Creative Commons Attribution-ShareAlike 4.0](https://creativecommons.org/licenses/by-sa/4.0/) and contain data from [GeoNames](https://www.geonames.org) under Creative Commons Attribution 3.0. Their own notices are in [LICENSE.txt](bin/GeoLite2/LICENSE.txt) and [COPYRIGHT.txt](bin/GeoLite2/COPYRIGHT.txt).

## License texts

[Font Awesome](colossus/static/vendor/fontawesome-free-5.1.0-web/LICENSE.txt) and [TinyMCE](colossus/static/vendor/tinymce/4.7.13/license.txt) have theirs next to their files.

### MIT

```text
Are You Sure      Copyright (c) 2012-2014, Chris Dance and PaperCut Software
Bootstrap         Copyright (c) 2011-2018 Twitter, Inc.
                  Copyright (c) 2011-2018 The Bootstrap Authors
Chart.js          Copyright (c) 2018 Chart.js Contributors
Feather           Copyright (c) 2013-2017 Cole Bemis
flag-icon-css     Copyright (c) 2013 Panayiotis Lipiridis
jQuery            Copyright JS Foundation and other contributors, https://js.foundation/
Moment.js         Copyright (c) JS Foundation and other contributors
Popper.js         Copyright (c) 2016 Federico Zivolo and contributors
Select2           Copyright (c) 2012-2017 Kevin Brown, Igor Vaynberg, and Select2 contributors
Tempus Dominus    Copyright (c) 2016 Tempus Dominus
                  Copyright 2016-2018 Jonathan Peterson

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Ace, BSD 3-Clause

```text
Copyright (c) 2010, Ajax.org B.V.
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:
    * Redistributions of source code must retain the above copyright
      notice, this list of conditions and the following disclaimer.
    * Redistributions in binary form must reproduce the above copyright
      notice, this list of conditions and the following disclaimer in the
      documentation and/or other materials provided with the distribution.
    * Neither the name of Ajax.org B.V. nor the
      names of its contributors may be used to endorse or promote products
      derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL AJAX.ORG B.V. BE LIABLE FOR ANY
DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
(INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND
ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```
