import asyncio
import random
import re
import os
import sys
import argparse
import yaml
import json
import time
from collections import defaultdict
from datetime import datetime, timedelta
from urllib.parse import urljoin, urlparse, parse_qs

from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import requests
from tqdm import tqdm


class CircuitBreaker:
    def __init__(self, failure_threshold=5, timeout=60):
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.failures = defaultdict(int)
        self.last_failure = defaultdict(lambda: None)
        self.opened = set()
    
    def is_open(self, key):
        if key in self.opened:
            if time.time() - self.last_failure[key] > self.timeout:
                self.opened.discard(key)
                self.failures[key] = 0
                return False
            return True
        return False
    
    def record_failure(self, key):
        self.failures[key] += 1
        self.last_failure[key] = time.time()
        if self.failures[key] >= self.failure_threshold:
            self.opened.add(key)
    
    def record_success(self, key):
        self.failures[key] = 0
        self.opened.discard(key)


circuit_breaker = CircuitBreaker(failure_threshold=3, timeout=120)


def exponential_backoff(attempt, base_delay=1, max_delay=30):
    delay = min(base_delay * (2 ** attempt) + random.uniform(0, 1), max_delay)
    return delay


def rate_limited(max_calls=10, window=60):
    calls = []
    def _rate_limit():
        now = time.time()
        calls[:] = [t for t in calls if now - t < window]
        if len(calls) >= max_calls:
            sleep_time = window - (now - calls[0])
            if sleep_time > 0:
                time.sleep(sleep_time)
        calls.append(time.time())
    return _rate_limit


api_rate_limit = rate_limited(max_calls=15, window=60)


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36 EdgA/133.0.0.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:126.0) Gecko/20100101 Firefox/126.0",
]

VIEWPORTS = [
    {"width": 1920, "height": 1080},
    {"width": 1536, "height": 864},
    {"width": 1440, "height": 900},
    {"width": 1366, "height": 768},
    {"width": 2560, "height": 1440},
    {"width": 1280, "height": 720},
]

PROXY_LIST = [
    None,
]

def get_proxy():
    proxy = random.choice(PROXY_LIST) if PROXY_LIST else None
    if proxy:
        return {"server": f"http://{proxy}"} if not proxy.startswith("http") else {"server": proxy}
    return None

STEEALTH_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
Object.defineProperty(navigator, 'plugins', { get: () => {
    const plugins = [];
    for (let i = 0; i < 5; i++) plugins.push({ name: 'Plugin ' + i, filename: 'plugin-' + i + '.dll' });
    return Object.defineProperties(plugins, {
        length: { value: 5 },
        0: { value: plugins[0] },
        1: { value: plugins[1] },
        2: { value: plugins[2] },
        3: { value: plugins[3] },
        4: { value: plugins[4] }
    });
}});
Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en', 'es'] });
Object.defineProperty(navigator, 'language', { get: () => 'en-US' });
Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
window.chrome = { runtime: {}, loadTimes: function(){}, csi: function(){} };
const originalQuery = window.navigator.permissions.query;
window.navigator.permissions.query = (parameters) => (
    parameters.name === 'notifications' ?
    Promise.resolve({ state: Notification.permission }) :
    originalQuery(parameters)
);
Object.defineProperty(navigator, 'permissions', { get: () => ({ query: (params) => Promise.resolve({ state: 'granted' }) }) });
Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => Math.floor(Math.random() * 4) + 8 });
Object.defineProperty(navigator, 'deviceMemory', { get: () => Math.floor(Math.random() * 4) + 8 });
const getContext = HTMLCanvasElement.prototype.getContext;
HTMLCanvasElement.prototype.getContext = function(type, attributes) {
    const context = getContext.call(this, type, attributes);
    if (type === '2d') {
        const originalFillText = context.fillText;
        context.fillText = function(...args) { return originalFillText.apply(this, args); };
    }
    return context;
};
CanvasRenderingContext2D.prototype.getImageData = function(x, y, w, h) {
    const canvas = this.canvas;
    const tempCanvas = document.createElement('canvas');
    tempCanvas.width = canvas.width;
    tempCanvas.height = canvas.height;
    const tempCtx = tempCanvas.getContext('2d');
    tempCtx.drawImage(canvas, 0, 0);
    const imageData = this.getImageData(x, y, w, h);
    const data = imageData.data;
    for (let i = 0; i < data.length; i += 4) {
        data[i] = (data[i] + 1) % 256;
        data[i + 1] = (data[i + 1] + 2) % 256;
        data[i + 2] = (data[i + 2] + 3) % 256;
    }
    return imageData;
};
window.matchMedia = window.matchMedia || function() { return { matches: false, addListener: () => {}, removeListener: () => {} }; };
if (window.screen) {
    Object.defineProperty(window.screen, 'availWidth', { get: () => window.screen.width });
    Object.defineProperty(window.screen, 'availHeight', { get: () => window.screen.height });
}
Object.defineProperty(URL, 'createObjectURL', { value: () => '' });
Navigator.prototype.getGamepads = () => Array(4).fill(null);
window.require = undefined;
"""

def get_stealth_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
    }

DEFAULT_COMPANIES = {
    "Anthropic": "https://www.anthropic.com/careers",
    "Databricks": "https://www.databricks.com/company/careers",
    "Together AI": "https://www.together.ai/careers",
    "Anduril": "https://www.anduril.com/careers",
    "xAI": "https://x.ai/careers",
    "Mistral AI": "https://mistral.ai/careers",
    "Scale AI": "https://scale.com/careers",
    "Stability AI": "https://stability.ai/careers",
    "Inflection": "https://inflection.ai/careers",
    "Figma": "https://figma.com/careers",
    "Cloudflare": "https://cloudflare.com/careers",
    "Datadog": "https://datadog.com/careers",
    "Elastic": "https://elastic.co/careers",
    "Vercel": "https://vercel.com/careers",
    "Okta": "https://okta.com/careers",
    "ClickHouse": "https://clickhouse.com/careers",
    "New Relic": "https://newrelic.com/careers",
    "Fivetran": "https://fivetran.com/careers",
    "Yugabyte": "https://yugabyte.com/careers",
    "Materialize": "https://materialize.com/careers",
    "SpaceX": "https://spacex.com/careers",
    "Rocket Lab": "https://rocketlab.com/careers",
    "Palantir": "https://palantir.com/careers",
    "Mercury": "https://mercury.com/careers",
    "Stripe": "https://stripe.com/jobs",
    "Brex": "https://brex.com/careers",
    "Braze": "https://braze.com/careers",
    "Twilio": "https://twilio.com/careers",
    "Plaid": "https://plaid.com/careers",
    "Klaviyo": "https://klaviyo.com/careers",
    "Asana": "https://asana.com/careers",
    "Airtable": "https://airtable.com/careers",
    "Webflow": "https://webflow.com/careers",
    "Square": "https://squareup.com/careers",
    "Zapier": "https://zapier.com/careers",
    "Airbnb": "https://airbnb.com/careers",
    "GitLab": "https://gitlab.com/jobs",
    "Lyft": "https://lyft.com/careers",
    "Instacart": "https://instacart.com/careers",
    "Pinterest": "https://pinterest.com/careers",
    "Dropbox": "https://dropbox.com/jobs",
    "Netlify": "https://netlify.com/careers",
    "Coinbase": "https://coinbase.com/careers",
    "Robinhood": "https://robinhood.com/us/en/about/careers/",
}

GREENHOUSE_APIS = {
    "anthropic": "https://boards-api.greenhouse.io/v1/boards/anthropic/jobs?content=true",
    "together": "https://boards-api.greenhouse.io/v1/boards/togetherai/jobs?content=true",
    "databricks": "https://boards-api.greenhouse.io/v1/boards/databricks/jobs?content=true",
    "scale": "https://boards-api.greenhouse.io/v1/boards/scaleai/jobs?content=true",
    "x": "https://boards-api.greenhouse.io/v1/boards/xai/jobs?content=true",
    "stability": "https://boards-api.greenhouse.io/v1/boards/stabilityai/jobs?content=true",
    "inflection": "https://boards-api.greenhouse.io/v1/boards/inflectionai/jobs?content=true",
    "nexus": "https://boards-api.greenhouse.io/v1/boards/nexus/jobs?content=true",
    "abacus": "https://boards-api.greenhouse.io/v1/boards/abacusai/jobs?content=true",
    "weave": "https://boards-api.greenhouse.io/v1/boards/weave/jobs?content=true",
    "figma": "https://boards-api.greenhouse.io/v1/boards/figma/jobs?content=true",
    "lightricks": "https://boards-api.greenhouse.io/v1/boards/lightricks/jobs?content=true",
    "typeface": "https://boards-api.greenhouse.io/v1/boards/typeface/jobs?content=true",
    "outrider": "https://boards-api.greenhouse.io/v1/boards/outrider/jobs?content=true",
    "fivetran": "https://boards-api.greenhouse.io/v1/boards/fivetran/jobs?content=true",
    "clickhouse": "https://boards-api.greenhouse.io/v1/boards/clickhouse/jobs?content=true",
    "materialize": "https://boards-api.greenhouse.io/v1/boards/materialize/jobs?content=true",
    "cloudflare": "https://boards-api.greenhouse.io/v1/boards/cloudflare/jobs?content=true",
    "fastly": "https://boards-api.greenhouse.io/v1/boards/fastly/jobs?content=true",
    "vercel": "https://boards-api.greenhouse.io/v1/boards/vercel/jobs?content=true",
    "yugabyte": "https://boards-api.greenhouse.io/v1/boards/yugabyte/jobs?content=true",
    "comet": "https://boards-api.greenhouse.io/v1/boards/comet/jobs?content=true",
    "dataiku": "https://boards-api.greenhouse.io/v1/boards/dataiku/jobs?content=true",
    "zscaler": "https://boards-api.greenhouse.io/v1/boards/zscaler/jobs?content=true",
    "okta": "https://boards-api.greenhouse.io/v1/boards/okta/jobs?content=true",
    "datadog": "https://boards-api.greenhouse.io/v1/boards/datadog/jobs?content=true",
    "newrelic": "https://boards-api.greenhouse.io/v1/boards/newrelic/jobs?content=true",
    "sumologic": "https://boards-api.greenhouse.io/v1/boards/sumologic/jobs?content=true",
    "elastic": "https://boards-api.greenhouse.io/v1/boards/elastic/jobs?content=true",
    "mongodb": "https://boards-api.greenhouse.io/v1/boards/mongodb/jobs?content=true",
    "planetscale": "https://boards-api.greenhouse.io/v1/boards/planetscale/jobs?content=true",
    "spacex": "https://boards-api.greenhouse.io/v1/boards/spacex/jobs?content=true",
    "rocketlab": "https://boards-api.greenhouse.io/v1/boards/rocketlab/jobs?content=true",
    "mercury": "https://boards-api.greenhouse.io/v1/boards/mercury/jobs?content=true",
    "purestorage": "https://boards-api.greenhouse.io/v1/boards/purestorage/jobs?content=true",
    "rubrik": "https://boards-api.greenhouse.io/v1/boards/rubrik/jobs?content=true",
    "dragos": "https://boards-api.greenhouse.io/v1/boards/dragos/jobs?content=true",
    "tanium": "https://boards-api.greenhouse.io/v1/boards/tanium/jobs?content=true",
    "axiom": "https://boards-api.greenhouse.io/v1/boards/axiom/jobs?content=true",
    "lincoln": "https://boards-api.greenhouse.io/v1/boards/lincoln/jobs?content=true",
    "trident": "https://boards-api.greenhouse.io/v1/boards/trident/jobs?content=true",
    "apex": "https://boards-api.greenhouse.io/v1/boards/apex/jobs?content=true",
    "anduril": "https://boards-api.greenhouse.io/v1/boards/andurilindustries/jobs?content=true",
    "stripe": "https://boards-api.greenhouse.io/v1/boards/stripe/jobs?content=true",
    "brex": "https://boards-api.greenhouse.io/v1/boards/brex/jobs?content=true",
    "intercom": "https://boards-api.greenhouse.io/v1/boards/intercom/jobs?content=true",
    "braze": "https://boards-api.greenhouse.io/v1/boards/braze/jobs?content=true",
    "twilio": "https://boards-api.greenhouse.io/v1/boards/twilio/jobs?content=true",
    "toast": "https://boards-api.greenhouse.io/v1/boards/toast/jobs?content=true",
    "klaviyo": "https://boards-api.greenhouse.io/v1/boards/klaviyo/jobs?content=true",
    "asana": "https://boards-api.greenhouse.io/v1/boards/asana/jobs?content=true",
    "airtable": "https://boards-api.greenhouse.io/v1/boards/airtable/jobs?content=true",
    "webflow": "https://boards-api.greenhouse.io/v1/boards/webflow/jobs?content=true",
    "square": "https://boards-api.greenhouse.io/v1/boards/square/jobs?content=true",
    "loom": "https://boards-api.greenhouse.io/v1/boards/loom/jobs?content=true",
    "calendly": "https://boards-api.greenhouse.io/v1/boards/calendly/jobs?content=true",
    "zapier": "https://boards-api.greenhouse.io/v1/boards/zapier/jobs?content=true",
    "miro": "https://boards-api.greenhouse.io/v1/boards/miro/jobs?content=true",
    "a16z": "https://boards-api.greenhouse.io/v1/boards/a16z/jobs?content=true",
    "airbnb": "https://boards-api.greenhouse.io/v1/boards/airbnb/jobs?content=true",
    "gitlab": "https://boards-api.greenhouse.io/v1/boards/gitlab/jobs?content=true",
    "lyft": "https://boards-api.greenhouse.io/v1/boards/lyft/jobs?content=true",
    "instacart": "https://boards-api.greenhouse.io/v1/boards/instacart/jobs?content=true",
    "pinterest": "https://boards-api.greenhouse.io/v1/boards/pinterest/jobs?content=true",
    "dropbox": "https://boards-api.greenhouse.io/v1/boards/dropbox/jobs?content=true",
    "linkedin": "https://boards-api.greenhouse.io/v1/boards/linkedin/jobs?content=true",
    "netlify": "https://boards-api.greenhouse.io/v1/boards/netlify/jobs?content=true",
    "coinbase": "https://boards-api.greenhouse.io/v1/boards/coinbase/jobs?content=true",
    "robinhood": "https://boards-api.greenhouse.io/v1/boards/robinhood/jobs?content=true",
    "notion": "https://boards-api.greenhouse.io/v1/boards/notion/jobs?content=true",
    "linear": "https://boards-api.greenhouse.io/v1/boards/linear/jobs?content=true",
    "figma": "https://boards-api.greenhouse.io/v1/boards/figma/jobs?content=true",
    "descript": "https://boards-api.greenhouse.io/v1/boards/descript/jobs?content=true",
    "reread": "https://boards-api.greenhouse.io/v1/boards/reread/jobs?content=true",
    "runway": "https://boards-api.greenhouse.io/v1/boards/runwayml/jobs?content=true",
    "characterai": "https://boards-api.greenhouse.io/v1/boards/characterai/jobs?content=true",
    "impossible": "https://boards-api.greenhouse.io/v1/boards/impossiblefoods/jobs?content=true",
    "scale": "https://boards-api.greenhouse.io/v1/boards/scaleai/jobs?content=true",
    "replicate": "https://boards-api.greenhouse.io/v1/boards/replicate/jobs?content=true",
    "cohere": "https://boards-api.greenhouse.io/v1/boards/cohere/jobs?content=true",
    "adept": "https://boards-api.greenhouse.io/v1/boards/adeptai/jobs?content=true",
    "hugging": "https://boards-api.greenhouse.io/v1/boards/huggingface/jobs?content=true",
    "sierra": "https://boards-api.greenhouse.io/v1/boards/sierra/jobs?content=true",
    "perplexity": "https://boards-api.greenhouse.io/v1/boards/perplexityai/jobs?content=true",
    "magic": "https://boards-api.greenhouse.io/v1/boards/magic/jobs?content=true",
    "symbolic": "https://boards-api.greenhouse.io/v1/boards/symbolicai/jobs?content=true",
    "ele": "https://boards-api.greenhouse.io/v1/boards/elevenlabs/jobs?content=true",
    "cerebras": "https://boards-api.greenhouse.io/v1/boards/cerebras/jobs?content=true",
    "groq": "https://boards-api.greenhouse.io/v1/boards/groq/jobs?content=true",
    "nvidia": "https://boards-api.greenhouse.io/v1/boards/nvidia/jobs?content=true",
    "tenable": "https://boards-api.greenhouse.io/v1/boards/tenable/jobs?content=true",
    "crowdstrike": "https://boards-api.greenhouse.io/v1/boards/crowdstrike/jobs?content=true",
    "sentinelone": "https://boards-api.greenhouse.io/v1/boards/sentinelone/jobs?content=true",
    "palantir": "https://boards-api.greenhouse.io/v1/boards/palantir/jobs?content=true",
    "shieldai": "https://boards-api.greenhouse.io/v1/boards/shieldai/jobs?content=true",
    "neon": "https://boards-api.greenhouse.io/v1/boards/neon/jobs?content=true",
    "turso": "https://boards-api.greenhouse.io/v1/boards/turso/jobs?content=true",
    "edgedb": "https://boards-api.greenhouse.io/v1/boards/edgedb/jobs?content=true",
    "clarifai": "https://boards-api.greenhouse.io/v1/boards/clarifai/jobs?content=true",
    "snorkel": "https://boards-api.greenhouse.io/v1/boards/snorkel/jobs?content=true",
    "superannotate": "https://boards-api.greenhouse.io/v1/boards/superannotate/jobs?content=true",
    "ai21": "https://boards-api.greenhouse.io/v1/boards/ai21/jobs?content=true",
    "writer": "https://boards-api.greenhouse.io/v1/boards/writer/jobs?content=true",
    "jasper": "https://boards-api.greenhouse.io/v1/boards/jasper/jobs?content=true",
    "mutual": "https://boards-api.greenhouse.io/v1/boards/mutual/jobs?content=true",
    "recur": "https://boards-api.greenhouse.io/v1/boards/recur/jobs?content=true",
    "braintrust": "https://boards-api.greenhouse.io/v1/boards/braintrust/jobs?content=true",
    "tome": "https://boards-api.greenhouse.io/v1/boards/tome/jobs?content=true",
    "gamma": "https://boards-api.greenhouse.io/v1/boards/gamma/jobs?content=true",
    "vimeo": "https://boards-api.greenhouse.io/v1/boards/vimeo/jobs?content=true",
    "fathom": "https://boards-api.greenhouse.io/v1/boards/fathom/jobs?content=true",
    "riverside": "https://boards-api.greenhouse.io/v1/boards/riverside/jobs?content=true",
    "descript": "https://boards-api.greenhouse.io/v1/boards/descript/jobs?content=true",
    "snack": "https://boards-api.greenhouse.io/v1/boards/snack/jobs?content=true",
    "substack": "https://boards-api.greenhouse.io/v1/boards/substack/jobs?content=true",
    "arc": "https://boards-api.greenhouse.io/v1/boards/arc/jobs?content=true",
    "phi": "https://boards-api.greenhouse.io/v1/boards/philips/jobs?content=true",
    "siemens": "https://boards-api.greenhouse.io/v1/boards/siemens/jobs?content=true",
    "bosch": "https://boards-api.greenhouse.io/v1/boards/bosch/jobs?content=true",
    "schneider": "https://boards-api.greenhouse.io/v1/boards/schneider/jobs?content=true",
    "emb": "https://boards-api.greenhouse.io/v1/boards/emb/jobs?content=true",
    "luminar": "https://boards-api.greenhouse.io/v1/boards/luminar/jobs?content=true",
    "rivian": "https://boards-api.greenhouse.io/v1/boards/rivian/jobs?content=true",
    "lucid": "https://boards-api.greenhouse.io/v1/boards/lucid/jobs?content=true",
    "cruise": "https://boards-api.greenhouse.io/v1/boards/cruise/jobs?content=true",
    "waymo": "https://boards-api.greenhouse.io/v1/boards/waymo/jobs?content=true",
    "zoox": "https://boards-api.greenhouse.io/v1/boards/zoox/jobs?content=true",
    "aurora": "https://boards-api.greenhouse.io/v1/boards/aurora/jobs?content=true",
    "nuro": "https://boards-api.greenhouse.io/v1/boards/nuro/jobs?content=true",
    "gopro": "https://boards-api.greenhouse.io/v1/boards/gopro/jobs?content=true",
    "fitbit": "https://boards-api.greenhouse.io/v1/boards/fitbit/jobs?content=true",
    "ring": "https://boards-api.greenhouse.io/v1/boards/ring/jobs?content=true",
    "blink": "https://boards-api.greenhouse.io/v1/boards/blink/jobs?content=true",
}

ASHBY_APIS = {
    "rippling": "https://api.ashbyhq.com/posting-info/job-board?companyId=rippling",
    "notion": "https://api.ashbyhq.com/posting-info/job-board?companyId=notion",
}

LEVER_APIS = {
    "mistral": "https://api.lever.co/v0/postings/mistral?mode=json",
    "plaid": "https://api.lever.co/v0/postings/plaid?mode=json",
    "robinhood": "https://api.lever.co/v0/postings/robinhood?mode=json",
    "affirm": "https://api.lever.co/v0/postings/affirm?mode=json",
    "coinbase": "https://api.lever.co/v0/postings/coinbase?mode=json",
    "brex": "https://api.lever.co/v0/postings/brex?mode=json",
    "scale": "https://api.lever.co/v0/postings/scale?mode=json",
    "anyscale": "https://api.lever.co/v0/postings/anyscale?mode=json",
    "neural": "https://api.lever.co/v0/postings/neural?mode=json",
    "anyscale": "https://api.lever.co/v0/postings/anyscale?mode=json",
    "together": "https://api.lever.co/v0/postings/together?mode=json",
    "replicate": "https://api.lever.co/v0/postings/replicate?mode=json",
    "clarifai": "https://api.lever.co/v0/postings/clarifai?mode=json",
    "snorkel": "https://api.lever.co/v0/postings/snorkel?mode=json",
    "human": "https://api.lever.co/v0/postings/human?mode=json",
    "imagen": "https://api.lever.co/v0/postings/imagen?mode=json",
    "writer": "https://api.lever.co/v0/postings/writer?mode=json",
    "jasper": "https://api.lever.co/v0/postings/jasper?mode=json",
    "synthesia": "https://api.lever.co/v0/postings/synthesia?mode=json",
    "runway": "https://api.lever.co/v0/postings/runway?mode=json",
    "stability": "https://api.lever.co/v0/postings/stability?mode=json",
    "cohere": "https://api.lever.co/v0/postings/cohere?mode=json",
    "adept": "https://api.lever.co/v0/postings/adept?mode=json",
    "inflection": "https://api.lever.co/v0/postings/inflection?mode=json",
}

WORKDAY_APIS = {
    "nvidia": "https://nvidia.wd5.myworkdayjobs.com/apiconsumer",
}

KEYWORDS = re.compile(r'(software engineer|ai engineer|research scientist|research engineer|machine learning|llm|platform|sre|security|product)', re.I)
BAD_PHRASES = re.compile(r'(intern|manager|director|vp|head of|contractor|entry.level|apply now|submit|skip to|try claude|claude code|products|pricing|log in|overview|help|security|platform overview)', re.I)

SENIOR_KEYWORDS = re.compile(r'(senior|staff|principal|lead|ii|iii|iv|sr\.|sr )', re.I)
JUNIOR_KEYWORDS = re.compile(r'(intern|entry.level|graduate|junior|jr\.|jr |associate|trainee)', re.I)

ROLE_TAGS = {
    "ai_ml": ["ai", "ml", "machine learning", "deep learning", "llm", "nlp", "computer vision", "generative", "genai"],
    "backend": ["backend", "backend engineer", "server", "api"],
    "frontend": ["frontend", "front-end", "web", "ui", "ux"],
    "fullstack": ["fullstack", "full-stack", "full stack"],
    "mobile": ["mobile", "ios", "android", "react native"],
    "devops": ["devops", "sre", "site reliability", "infrastructure", "platform"],
    "data": ["data engineer", "data scientist", "analytics", "data analyst"],
    "security": ["security", "infosec", "cybersecurity"],
    "product": ["product manager", "pm", "program manager"],
}

def get_realistic_headers(referer=""):
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none" if not referer else "same-origin",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
        "Referer": referer,
    }

def is_likely_job_title(title: str) -> bool:
    if not title or len(title.strip()) < 15:
        return False
    if BAD_PHRASES.search(title):
        return False
    return bool(KEYWORDS.search(title))

def clean_title(title: str) -> str:
    title = re.sub(r'(New York City|San Francisco|Seattle|Bay Area|Remote|Apply|New York|London|Singapore|Overview).*', '', title, flags=re.I).strip()
    return re.sub(r'\s+', ' ', title).strip()

def clean_html(text: str) -> str:
    from html import unescape
    text = unescape(text)
    text = re.sub(r'<br\s*/?>', ' ', text)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


REQUIREMENTS_PATTERNS = [
    (re.compile(r'(?:minimum|required|必备|you must|essential|qualification)s?[:\s]*([^\n]+)', re.I), 'requirements'),
    (re.compile(r'(?:experience|expertise|skills?)[:\s]*([^\n]+)', re.I), 'experience'),
    (re.compile(r'(?:education|degree|qualification)s?[:\s]*([^\n]+)', re.I), 'education'),
    (re.compile(r'(?:responsibilities|duties|what you\'ll do)[:\s]*([^\n]+)', re.I), 'responsibilities'),
    (re.compile(r'(?:preferred|nice to have|bonus|plus)[:\s]*([^\n]+)', re.I), 'preferred'),
]

TECH_KEYWORDS = re.compile(
    r'\b(python|java|javascript|typescript|go|rust|c\+\+|sql|react|vue|angular|'
    r'tensorflow|pytorch|sklearn|numpy|pandas|spark|hadoop|kubernetes|docker|'
    r'aws|azure|gcp|kubernetes|mlops|llm|gpt|bert|transformer|rag|vector|'
    r'postgres|mysql|redis|mongodb|elasticsearch|kafka|grpc|rest|graphql)\b',
    re.I
)


def extract_requirements(description: str) -> dict:
    if not description:
        return {'summary': '', 'tech': [], 'years': None}
    
    lines = description.split('.')
    key_lines = []
    
    for pattern, label in REQUIREMENTS_PATTERNS:
        matches = pattern.findall(description)
        for match in matches[:2]:
            if len(match) > 30:
                key_lines.append(match.strip()[:200])
    
    tech_stack = list(set(TECH_KEYWORDS.findall(description)))[:15]
    
    years_match = re.search(r'(\d+)\+?\s*(?:years?|yrs?)\s*(?:of\s*)?(?:experience|exp)', description, re.I)
    years_exp = int(years_match.group(1)) if years_match else None
    
    summary = ' '.join(key_lines[:3])[:300] if key_lines else description[:200] + "..."
    
    return {
        'summary': summary,
        'tech': tech_stack,
        'years': years_exp
    }


def get_cover_letter_context(job: dict) -> str:
    reqs = extract_requirements(job.get('description', ''))
    
    parts = []
    
    if job.get('seniority') == 'senior':
        parts.append("Demonstrate 5+ years of relevant experience and track record of delivering complex projects.")
    elif job.get('seniority') == 'mid':
        parts.append("Highlight 2-4 years of hands-on experience with relevant technologies.")
    
    if reqs['tech']:
        top_tech = reqs['tech'][:5]
        parts.append(f"Emphasize proficiency in: {', '.join(top_tech)}.")
    
    if reqs['years']:
        parts.append(f"Address {reqs['years']}+ years experience requirement directly.")
    
    role_types = job.get('role', [])
    if 'ml-engineer' in role_types:
        parts.append("Discuss specific ML projects, model training experience, and production deployments.")
    elif 'research' in role_types:
        parts.append("Highlight publications, research experience, and academic background.")
    elif 'infrastructure' in role_types:
        parts.append("Emphasize scale, reliability, and distributed systems experience.")
    
    if job.get('tags'):
        if 'visa-sponsorship' in job.get('tags', []):
            parts.append("Confirm eligibility for visa sponsorship if applicable.")
        if 'clearance' in job.get('tags', []):
            parts.append("Address security clearance status explicitly.")
    
    return ' '.join(parts)

def extract_short_description(elem):
    text = elem.get_text(strip=True)
    if 60 < len(text) < 400 and not re.search(r'©|privacy|terms|cookie', text, re.I):
        return text[:320] + "..." if len(text) > 320 else text
    parent = elem.parent
    if parent:
        p_text = parent.get_text(strip=True)
        if 80 < len(p_text) < 450 and not re.search(r'©|privacy', p_text, re.I):
            return p_text[:320] + "..."
    return ""

AI_ML_KEYWORDS = re.compile(r'(ai engineer|ml engineer|machine learning|deep learning|llm|nlp|natural language|computer vision|agent|agentic|generative|genai|artificial intelligence|data scientist|research scientist|research engineer|platform engineer|infrastructure|distributed systems|sre|security researcher|applied scientist)', re.I)
EXCLUDE_PHRASES = re.compile(r'(intern|internship|contractor|contract \(|\bco-op\b|entry level|graduate|student program|apprentice|summer 202|phd|postdoc|post-doc)', re.I)
REMOTE_ONLY = False
LOCATION_KEYWORDS = []

def set_location_filter(locations: list, remote_only: bool = False):
    global REMOTE_ONLY, LOCATION_KEYWORDS
    REMOTE_ONLY = remote_only
    LOCATION_KEYWORDS = [loc.lower() for loc in locations]

def matches_ai_ml_filter(title: str) -> bool:
    return bool(AI_ML_KEYWORDS.search(title))

def is_excluded_level(title: str) -> bool:
    return bool(EXCLUDE_PHRASES.search(title))

def matches_location_filter(location: str) -> bool:
    if not location:
        return False
    loc_lower = location.lower()
    if REMOTE_ONLY:
        return 'remote' in loc_lower or 'hybrid' in loc_lower
    if LOCATION_KEYWORDS:
        return any(kw in loc_lower for kw in LOCATION_KEYWORDS)
    return True  # No filter = accept all

def filter_jobs(jobs: list, include_intern: bool = False, min_level: str = "mid") -> list:
    filtered = []
    for job in jobs:
        title = job.get("job_title", "")
        location = job.get("location", "")
        if not matches_ai_ml_filter(title):
            continue
        if not include_intern and is_excluded_level(title):
            continue
        if not matches_location_filter(location):
            continue
        filtered.append(job)
    return filtered


SENIORITY_PATTERNS = [
    (re.compile(r'\b(staff|principal|senior architect)\b', re.I), 'senior'),
    (re.compile(r'\b(senior|sr\.?|sr )\b', re.I), 'senior'),
    (re.compile(r'\b(junior|jr\.?|jr |entry.?(level)?|associate)\b', re.I), 'junior'),
    (re.compile(r'\b(intern|internship|trainee|graduate)\b', re.I), 'intern'),
]

ROLE_PATTERNS = [
    (re.compile(r'\b(ml engineer|ai engineer|machine learning engineer|deep learning)\b', re.I), 'ml-engineer'),
    (re.compile(r'\b(research scientist|research engineer|applied scientist)\b', re.I), 'research'),
    (re.compile(r'\b(backend|back.end|server.side|api)\b', re.I), 'backend'),
    (re.compile(r'\b(frontend|front.end|ui|ux)\b', re.I), 'frontend'),
    (re.compile(r'\b(fullstack|full.stack|full stack)\b', re.I), 'fullstack'),
    (re.compile(r'\b(mobile|ios|android|react native)\b', re.I), 'mobile'),
    (re.compile(r'\b(devops|sre|site reliability|infrastructure|platform engineer)\b', re.I), 'infrastructure'),
    (re.compile(r'\b(data engineer|data scientist|analytics)\b', re.I), 'data'),
    (re.compile(r'\b(security|infosec|cybersecurity)\b', re.I), 'security'),
    (re.compile(r'\b(product manager|pm|program manager)\b', re.I), 'product'),
]

TAG_PATTERNS = [
    (re.compile(r'\bremote\b', re.I), 'remote'),
    (re.compile(r'\bhybrid\b', re.I), 'hybrid'),
    (re.compile(r'\b(sponsorship|visa|h1b|green card)\b', re.I), 'visa-sponsorship'),
    (re.compile(r'\b(clearance|secret|top secret|ts/sci)\b', re.I), 'clearance'),
    (re.compile(r'\b(founding|cofounder|co-founder)\b', re.I), 'founding'),
    (re.compile(r'\b(contract|freelance|temp)\b', re.I), 'contract'),
]


def extract_seniority(title: str) -> str:
    for pattern, level in SENIORITY_PATTERNS:
        if pattern.search(title):
            return level
    return 'mid'


def extract_role_tags(title: str) -> list:
    tags = []
    for pattern, tag in ROLE_PATTERNS:
        if pattern.search(title):
            tags.append(tag)
    return tags if tags else ['general']


def extract_job_tags(title: str, description: str = "") -> list:
    text = f"{title} {description}".lower()
    tags = []
    for pattern, tag in TAG_PATTERNS:
        if pattern.search(text):
            tags.append(tag)
    return tags


def classify_job(job: dict) -> dict:
    title = job.get("job_title", "")
    description = job.get("description_snippet", "")
    
    return {
        "seniority": extract_seniority(title),
        "role_type": extract_role_tags(title),
        "tags": extract_job_tags(title, description)
    }


def normalize_job_key(title: str, url: str) -> str:
    title_norm = re.sub(r'[^\w\s]', '', title.lower())
    title_norm = re.sub(r'\s+', ' ', title_norm).strip()
    url_norm = url.split('?')[0].split('#')[0].rstrip('/').lower()
    return f"{title_norm}|{url_norm}"


def deduplicate_jobs(jobs: list) -> list:
    seen = set()
    unique = []
    for job in jobs:
        key = normalize_job_key(job.get("job_title", ""), job.get("job_url", ""))
        if key not in seen:
            seen.add(key)
            unique.append(job)
    return unique


COMPANY_METADATA = {
    "Anthropic": {"industry": "AI Safety", "stage": "Late", "headcount": "200-500"},
    "Databricks": {"industry": "Data/ML Platform", "stage": "Public", "headcount": "5000+"},
    "Mistral AI": {"industry": "LLM", "stage": "Early", "headcount": "50-200"},
    "Scale AI": {"industry": "Data Labeling", "stage": "Late", "headcount": "500-1000"},
    "Anduril": {"industry": "Defense Tech", "stage": "Late", "headcount": "1000+"},
    "Stripe": {"industry": "Fintech", "stage": "Public", "headcount": "7000+"},
    "Airbnb": {"industry": "Travel", "stage": "Public", "headcount": "6000+"},
    "Figma": {"industry": "Design", "stage": "Public", "headcount": "1000+"},
    "Coinbase": {"industry": "Crypto", "stage": "Public", "headcount": "3000+"},
    "Datadog": {"industry": "Observability", "stage": "Public", "headcount": "4000+"},
    "Cloudflare": {"industry": "Networking", "stage": "Public", "headcount": "3000+"},
    "Palantir": {"industry": "Data Analytics", "stage": "Public", "headcount": "3000+"},
    "Pinterest": {"industry": "Social Media", "stage": "Public", "headcount": "3000+"},
    "Lyft": {"industry": "Rideshare", "stage": "Public", "headcount": "5000+"},
    "GitLab": {"industry": "DevOps", "stage": "Public", "headcount": "2000+"},
    "Instacart": {"industry": "Grocery", "stage": "Public", "headcount": "1000+"},
    "Dropbox": {"industry": "Cloud Storage", "stage": "Public", "headcount": "2000+"},
    "Netlify": {"industry": "Web Platform", "stage": "Late", "headcount": "300-500"},
    "Vercel": {"industry": "Web Platform", "stage": "Late", "headcount": "200-500"},
    "Elastic": {"industry": "Search/DB", "stage": "Public", "headcount": "3000+"},
    "Twilio": {"industry": "Communications", "stage": "Public", "headcount": "8000+"},
    "Asana": {"industry": "Productivity", "stage": "Public", "headcount": "1000+"},
    "Klaviyo": {"industry": "Marketing Tech", "stage": "Public", "headcount": "2000+"},
    "Brex": {"industry": "Fintech", "stage": "Late", "headcount": "500-1000"},
    "Robinhood": {"industry": "Fintech", "stage": "Public", "headcount": "3000+"},
    "SpaceX": {"industry": "Aerospace", "stage": "Private", "headcount": "10000+"},
    "Rocket Lab": {"industry": "Aerospace", "stage": "Public", "headcount": "1000+"},
    "Together AI": {"industry": "AI/ML Platform", "stage": "Early", "headcount": "50-200"},
    "Stability AI": {"industry": "Generative AI", "stage": "Early", "headcount": "100-500"},
    "Inflection": {"industry": "AI", "stage": "Mid", "headcount": "50-200"},
    "xAI": {"industry": "AI", "stage": "Early", "headcount": "20-100"},
}

def parse_args():
    parser = argparse.ArgumentParser(description="AI/Tech Job Scraper")
    parser.add_argument("--location", "-l", nargs="+", default=["Remote", "Bay Area"],
                        help="Location keywords to match (e.g., 'San Francisco' 'Bay Area' 'Remote')")
    parser.add_argument("--remote-only", action="store_true",
                        help="Only show remote/hybrid jobs")
    parser.add_argument("--include-interns", action="store_true",
                        help="Include internships and entry-level positions")
    parser.add_argument("--min-level", choices=["intern", "entry", "mid", "senior"], default="mid",
                        help="Minimum experience level")
    parser.add_argument("--output", "-o", default="data/results.yaml",
                        help="Output file path")
    parser.add_argument("--companies", nargs="*",
                        help="Specific companies to scrape (default: all)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Test scrape without saving results")
    parser.add_argument("--incremental", action="store_true",
                        help="Only scrape companies that had 0 jobs in previous run")
    parser.add_argument("--watch", "-w", action="store_true",
                        help="Watch mode: re-scrape periodically")
    parser.add_argument("--interval", type=int, default=3600,
                        help="Interval in seconds for watch mode (default: 3600)")
    parser.add_argument("--search", "-s",
                        help="Search jobs in results file (live search)")
    return parser.parse_args()

def format_job_for_yaml(job: dict) -> dict:
    classification = classify_job(job)
    requirements = extract_requirements(job.get("description_snippet", ""))
    cover_letter = get_cover_letter_context(job)
    
    result = {
        "title": job.get("job_title", ""),
        "location": job.get("location", "Bay Area / Remote"),
        "url": job.get("job_url", ""),
        "description": clean_html(job.get("description_snippet", ""))[:280] if job.get("description_snippet") else "",
        "source": job.get("source", "company"),
        "seniority": classification["seniority"],
        "role": classification["role_type"],
        "tags": classification["tags"],
    }
    if job.get("salary_range"):
        result["salary"] = job["salary_range"]
    if requirements['tech']:
        result["tech_stack"] = requirements['tech']
    if requirements['years']:
        result["years_exp"] = requirements['years']
    if cover_letter:
        result["cover_letter"] = cover_letter
    return result

def extract_salary_greenhouse(job: dict) -> str:
    metadata = job.get("metadata", [])
    if isinstance(metadata, list):
        for meta in metadata:
            if isinstance(meta, dict) and "salary" in str(meta.get("name", "")).lower():
                value = meta.get("value", "")
                if value:
                    return str(value)
    custom_fields = job.get("custom_fields", [])
    if isinstance(custom_fields, list):
        for field in custom_fields:
            if isinstance(field, dict) and "salary" in str(field.get("name", "")).lower():
                value = field.get("value", "")
                if value:
                    return str(value)
    return ""


def try_greenhouse_api(company_key: str, max_pages: int = 10) -> list:
    base_url = GREENHOUSE_APIS.get(company_key)
    if not base_url:
        return []
    
    if circuit_breaker.is_open(company_key):
        return []
    
    all_jobs = []
    parsed = urlparse(base_url)
    base_path = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    
    for page in range(1, max_pages + 1):
        page_url = f"{base_path}?content=true&page={page}"
        for attempt in range(3):
            try:
                api_rate_limit()
                resp = requests.get(page_url, headers=get_realistic_headers(), timeout=30)
                
                if resp.status_code == 429:
                    wait = exponential_backoff(attempt)
                    time.sleep(wait)
                    continue
                
                if resp.status_code != 200:
                    if page == 1:
                        circuit_breaker.record_failure(company_key)
                    break
                
                circuit_breaker.record_success(company_key)
                data = resp.json()
                jobs = data.get("jobs", [])
                if not jobs:
                    return all_jobs
                    
                for job in jobs:
                    loc = job.get("location", {})
                    location = loc.get("name", "Remote") if isinstance(loc, dict) else (loc or "Remote")
                    salary = extract_salary_greenhouse(job)
                    all_jobs.append({
                        "job_title": job.get("title", ""),
                        "location": location,
                        "job_url": job.get("absolute_url", ""),
                        "description_snippet": job.get("content", "")[:300] if job.get("content") else "",
                        "salary_range": salary,
                        "source": "greenhouse_api"
                    })
                
                if len(jobs) < 100:
                    return all_jobs
                break
                
            except requests.exceptions.Timeout:
                if attempt == 2:
                    circuit_breaker.record_failure(company_key)
                    return all_jobs
                time.sleep(exponential_backoff(attempt))
            except Exception as e:
                if attempt == 2:
                    circuit_breaker.record_failure(company_key)
                    return all_jobs
                time.sleep(exponential_backoff(attempt))
    
    return all_jobs

def try_ashby_api(company_key: str) -> list:
    api_url = ASHBY_APIS.get(company_key)
    if not api_url:
        return []
    
    if circuit_breaker.is_open(f"ashby_{company_key}"):
        return []
    
    for attempt in range(3):
        try:
            api_rate_limit()
            resp = requests.get(api_url, headers=get_realistic_headers(), timeout=30)
            
            if resp.status_code == 429:
                time.sleep(exponential_backoff(attempt))
                continue
            
            if resp.status_code != 200:
                circuit_breaker.record_failure(f"ashby_{company_key}")
                return []
            
            circuit_breaker.record_success(f"ashby_{company_key}")
            data = resp.json()
            jobs = []
            departments = data.get("departments", []) if isinstance(data, dict) else []
            for dept in departments:
                for job in dept.get("jobs", []):
                    jobs.append({
                        "job_title": job.get("title", ""),
                        "location": job.get("location", {}).get("name", "Bay Area / Remote") if isinstance(job.get("location"), dict) else "Bay Area / Remote",
                        "job_url": job.get("hostedUrl", ""),
                        "description_snippet": "",
                        "salary_range": "",
                        "source": "ashby_api"
                    })
            return jobs
        except requests.exceptions.Timeout:
            if attempt == 2:
                circuit_breaker.record_failure(f"ashby_{company_key}")
                return []
            time.sleep(exponential_backoff(attempt))
        except Exception:
            if attempt == 2:
                circuit_breaker.record_failure(f"ashby_{company_key}")
                return []
            time.sleep(exponential_backoff(attempt))
    return []

def extract_salary_lever(job: dict) -> str:
    compensation = job.get("compensation", "")
    if compensation:
        return compensation
    
    pay_rate = job.get("payRate", {})
    if isinstance(pay_rate, dict):
        amount = pay_rate.get("amount", "")
        unit = pay_rate.get("unit", "")
        if amount:
            return f"{amount} {unit}".strip()
    
    return ""


def try_lever_api(company_key: str) -> list:
    api_url = LEVER_APIS.get(company_key)
    if not api_url:
        return []
    
    if circuit_breaker.is_open(f"lever_{company_key}"):
        return []
    
    for attempt in range(3):
        try:
            api_rate_limit()
            resp = requests.get(api_url, headers=get_realistic_headers(), timeout=30)
            
            if resp.status_code == 429:
                time.sleep(exponential_backoff(attempt))
                continue
            
            if resp.status_code != 200:
                circuit_breaker.record_failure(f"lever_{company_key}")
                return []
            
            circuit_breaker.record_success(f"lever_{company_key}")
            data = resp.json()
            jobs = []
            for job in data if isinstance(data, list) else data.get("data", []):
                salary = extract_salary_lever(job)
                jobs.append({
                    "job_title": job.get("text", "") or job.get("title", ""),
                    "location": job.get("location", "Bay Area / Remote"),
                    "job_url": job.get("absoluteUrl", "") or job.get("hostedUrl", ""),
                    "description_snippet": job.get("description", "")[:300] if job.get("description") else "",
                    "salary_range": salary,
                    "source": "lever_api"
                })
            return jobs
        except requests.exceptions.Timeout:
            if attempt == 2:
                circuit_breaker.record_failure(f"lever_{company_key}")
                return []
            time.sleep(exponential_backoff(attempt))
        except Exception:
            if attempt == 2:
                circuit_breaker.record_failure(f"lever_{company_key}")
                return []
            time.sleep(exponential_backoff(attempt))
    return []

def try_all_apis(company_key: str) -> list:
    for api_fn, name in [
        (try_greenhouse_api, "Greenhouse"),
        (try_ashby_api, "Ashby"),
        (try_lever_api, "Lever"),
    ]:
        jobs = api_fn(company_key)
        if jobs:
            return jobs, name
    return [], ""

async def human_like_scroll(page, intensity=6):
    for _ in range(intensity):
        await page.evaluate("window.scrollBy(0, Math.random()*700 + 300)")
        await asyncio.sleep(random.uniform(0.6, 1.4))
    await asyncio.sleep(1.2)

async def apply_stealth_async(context):
    await context.add_init_script(STEEALTH_SCRIPT)
    await context.set_extra_http_headers(get_stealth_headers())
    await context.set_default_timeout(90000)

async def try_playwright_with_retry(page, url, max_retries=3):
    for attempt in range(max_retries):
        try:
            viewport = random.choice(VIEWPORTS)
            await page.context.set_viewport_size(viewport)
            
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            
            await asyncio.sleep(random.uniform(1, 3))
            await human_like_scroll(page, random.randint(3, 8))
            
            return await page.content()
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 2
                await asyncio.sleep(wait_time)
            else:
                raise e
    return None

COMPANY_KEY_MAP = {
    "sierra": "sierra",
    "anthropic": "anthropic",
    "perplexity ai": "perplexity",
    "scale ai": "scale",
    "databricks": "databricks",
    "together ai": "together",
    "openai": "openai",
    "anduril": "anduril",
    "nvidia": "nvidia",
    "xai": "x",
    "adept": "adept",
    "character.ai": "characterai",
    "runway": "runway",
    "cohere": "cohere",
    "mistral ai": "mistral",
    "elevenlabs": "elevenlabs",
    "cerebras": "cerebras",
    "groq": "groq",
    "replicate": "replicate",
    "magic": "magic",
    "symbolic ai": "symbolic",
    "hugging face": "hugging",
    "stability ai": "stability",
    "inflection": "inflection",
    "nexus": "nexus",
    "abacus ai": "abacus",
    "weave": "weave",
    "figma": "figma",
    "palo alto networks": "paloalto",
    "cribl": "cribl",
    "clarifai": "clarifai",
    "snorkel": "snorkel",
    "superannotate": "superannotate",
    "cloudflare": "cloudflare",
    "mongodb": "mongodb",
    "datadog": "datadog",
    "elastic": "elastic",
    "vercel": "vercel",
    "fastly": "fastly",
    "okta": "okta",
    "zscaler": "zscaler",
    "lightricks": "lightricks",
    "typeface": "typeface",
    "clickhouse": "clickhouse",
    "planetscale": "planetscale",
    "new relic": "newrelic",
    "sumo logic": "sumologic",
    "fivetran": "fivetran",
    "yugabyte": "yugabyte",
    "materialize": "materialize",
    "outrider": "outrider",
    "comet": "comet",
    "dataiku": "dataiku",
    "edgedb": "edgedb",
    "neon": "neon",
    "turso": "turso",
    "spacex": "spacex",
    "rocket lab": "rocketlab",
    "palantir": "palantir",
    "shield ai": "shieldai",
    "mercury": "mercury",
    "pure storage": "purestorage",
    "rubrik": "rubrik",
    "dragos": "dragos",
    "tanium": "tanium",
    "tenable": "tenable",
    "crowdstrike": "crowdstrike",
    "sentinelone": "sentinelone",
    "axiom": "axiom",
    "iai": "iai",
    "apex": "apex",
    "lincoln": "lincoln",
    "trident": "trident",
    "shield": "shield",
    "stripe": "stripe",
    "brex": "brex",
    "intercom": "intercom",
    "braze": "braze",
    "twilio": "twilio",
    "plaid": "plaid",
    "toast": "toast",
    "klaviyo": "klaviyo",
    "asana": "asana",
    "airtable": "airtable",
    "webflow": "webflow",
    "square": "square",
    "loom": "loom",
    "calendly": "calendly",
    "zapier": "zapier",
    "miro": "miro",
    "a16z": "a16z",
    "airbnb": "airbnb",
    "gitlab": "gitlab",
    "lyft": "lyft",
    "instacart": "instacart",
    "pinterest": "pinterest",
    "dropbox": "dropbox",
    "linkedin": "linkedin",
    "netlify": "netlify",
    "coinbase": "coinbase",
    "robinhood": "robinhood",
}

def get_company_key(company_name: str) -> str:
    name_lower = company_name.lower().strip()
    if name_lower in COMPANY_KEY_MAP:
        return COMPANY_KEY_MAP[name_lower]
    return name_lower.replace(" ", "").replace(".", "")

async def scrape_company(page, company_name: str, base_url: str):
    print(f"  → Scraping {company_name}...")
    jobs = []
    seen = set()
    company_key = get_company_key(company_name)
    content = None

    api_jobs, api_name = try_all_apis(company_key)
    if api_jobs:
        print(f"    → Found {len(api_jobs)} jobs via {api_name} API for {company_name}")
        for job in api_jobs:
            key = f"{job['job_title'].lower()}|{job['job_url']}"
            if key not in seen:
                seen.add(key)
                jobs.append(job)

    if not jobs:
        try:
            timeout = 120000 if "anthropic" in base_url.lower() else 90000
            await page.goto(base_url, wait_until="commit", timeout=timeout)
            if "anthropic" in base_url.lower():
                await asyncio.sleep(5)
            await human_like_scroll(page, 10 if "anthropic" in base_url.lower() else 6)
            content = await page.content()
        except Exception as e:
            print(f"    Playwright failed for {company_name}: {e}")

    if content is None and not jobs:
        print(f"    Trying requests fallback for {company_name}...")
        try:
            headers = get_realistic_headers("https://www.google.com")
            r = requests.get(base_url, headers=headers, timeout=45, allow_redirects=True)
            r.raise_for_status()
            content = r.text
        except Exception as e:
            print(f"    Requests fallback failed for {company_name}: {e}")

    if content:
        soup = BeautifulSoup(content, "html.parser")

        candidates = soup.select("h1, h2, h3, h4, a[href*='job'], a[href*='position'], div[class*='job'], div[class*='card'], li[class*='position']")

        for elem in candidates:
            title = elem.get_text(strip=True)
            if not is_likely_job_title(title):
                continue

            link = elem.find("a") if elem.name != "a" else elem
            job_url = urljoin(base_url, link.get("href", "")) if link and link.get("href") else base_url

            key = f"{title.lower()}|{job_url}"
            if key in seen:
                continue
            seen.add(key)

            jobs.append({
                "job_title": clean_title(title),
                "location": "Bay Area / Remote",
                "job_url": job_url,
                "description_snippet": extract_short_description(elem),
                "salary_range": "",
                "source": "company"
            })

        if any(x in base_url.lower() for x in ["anthropic", "sierra", "perplexity", "greenhouse", "scale"]):
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if any(k in href for k in ["/jobs/", "/job/", "greenhouse.io/jobs", "position", "careers"]):
                    title = a.get_text(strip=True)
                    if is_likely_job_title(title):
                        full_url = urljoin(base_url, href)
                        key = f"{title.lower()}|{full_url}"
                        if key not in seen:
                            seen.add(key)
                            jobs.append({
                                "job_title": clean_title(title),
                                "location": "Bay Area / Remote",
                                "job_url": full_url,
                                "description_snippet": extract_short_description(a),
                                "salary_range": "",
                                "source": "company"
                            })

    print(f"    → Found {len(jobs)} unique jobs for {company_name}")
    return company_name, deduplicate_jobs(jobs)

def load_previous_results() -> dict:
    prev_path = "data/previous_results.json"
    if os.path.exists(prev_path):
        with open(prev_path) as f:
            return json.load(f)
    return {}


def save_previous_results(results: dict):
    prev_path = "data/previous_results.json"
    os.makedirs("data", exist_ok=True)
    with open(prev_path, "w") as f:
        json.dump(results, f, indent=2)


def search_results_file(query: str):
    results_path = "data/results.yaml"
    if not os.path.exists(results_path):
        print(f"Results file not found: {results_path}")
        print("Run the scraper first: python scrape_parallel.py")
        return
    
    with open(results_path) as f:
        data = yaml.safe_load(f)
    
    query_lower = query.lower()
    matches = []
    
    for company, info in data.get("companies", {}).items():
        for job in info.get("jobs", []):
            title = job.get("title", "").lower()
            location = job.get("location", "").lower()
            description = job.get("description", "").lower()
            
            if query_lower in title or query_lower in location or query_lower in description:
                matches.append({
                    "company": company,
                    **job
                })
    
    if not matches:
        print(f"No jobs matching '{query}'")
        return
    
    print(f"\nFound {len(matches)} matching jobs:\n")
    print("-" * 80)
    for job in matches[:50]:
        print(f"[{job['company']}] {job['title']}")
        print(f"  📍 {job.get('location', 'N/A')} | {job.get('seniority', 'N/A')}")
        print(f"  {job.get('url', '')}")
        if job.get('tech_stack'):
            print(f"  Tech: {', '.join(job['tech_stack'][:5])}")
        print()
    
    if len(matches) > 50:
        print(f"... and {len(matches) - 50} more. Use viewer for full list.")


def run_watch_mode(args):
    while True:
        try:
            print(f"\n{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - Starting scrape...")
            asyncio.run(run_single_scrape(args))
            print(f"Scrape complete. Next run in {args.interval} seconds...")
            time.sleep(args.interval)
        except KeyboardInterrupt:
            print("\n\nWatch mode stopped.")
            break
        except Exception as e:
            print(f"Error in watch mode: {e}")
            print(f"Retrying in {args.interval} seconds...")
            time.sleep(args.interval)


async def run_single_scrape(args):
    global circuit_breaker
    circuit_breaker = CircuitBreaker(failure_threshold=3, timeout=120)
    
    set_location_filter(args.location, args.remote_only)
    
    companies_to_scrape = [
        {"name": name, "careers_url": url}
        for name, url in DEFAULT_COMPANIES.items()
        if not args.companies or name.lower() in [c.lower() for c in args.companies]
    ]
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=random.choice(USER_AGENTS),
            viewport={"width": 1920, "height": 1080},
            locale="en-US"
        )
        page = await context.new_page()
        
        tasks = [scrape_company(page, comp["name"], comp["careers_url"]) for comp in companies_to_scrape]
        
        results = []
        for coro in asyncio.as_completed(tasks):
            result = await coro
            results.append(result)
        
        await browser.close()
    
    all_jobs_by_company = defaultdict(list)
    for result in results:
        if isinstance(result, tuple):
            company_name, jobs = result
            all_jobs_by_company[company_name].extend(jobs)
    
    all_filtered = defaultdict(list)
    for company, jobs in all_jobs_by_company.items():
        filtered = filter_jobs(jobs, include_intern=args.include_interns)
        if filtered:
            all_filtered[company] = filtered[:50]
    
    total_jobs = sum(len(jobs) for jobs in all_jobs_by_company.values())
    total_filtered = sum(len(jobs) for jobs in all_filtered.values() if isinstance(jobs, list))
    sources = defaultdict(int)
    for jobs in all_jobs_by_company.values():
        for job in jobs:
            sources[job.get("source", "unknown")] += 1
    
    output_data = {
        "summary": {
            "total_jobs": total_jobs,
            "total_filtered": total_filtered,
            "companies_scraped": len(all_jobs_by_company),
            "companies_with_jobs": sum(1 for jobs in all_jobs_by_company.values() if jobs),
            "companies_with_filtered_jobs": sum(1 for jobs in all_filtered.values() if isinstance(jobs, list) and jobs),
            "filters": {
                "location": args.location if not args.remote_only else ["Remote only"],
                "remote_only": args.remote_only,
                "include_interns": args.include_interns,
            },
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "sources": dict(sources)
        },
        "companies": {}
    }
    
    for company in sorted(all_jobs_by_company.keys()):
        jobs = all_jobs_by_company[company]
        filtered = all_filtered.get(company, [])
        output_data["companies"][company] = {
            "count": len(jobs),
            "ai_ml_count": len(filtered),
            "jobs": [format_job_for_yaml(job) for job in filtered]
        }
    
    save_previous_results(output_data)
    
    os.makedirs(os.path.dirname(args.output) or "data", exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        yaml.dump(output_data, f, default_flow_style=False, sort_keys=False, width=120, allow_unicode=True)
    
    json_output = args.output.replace(".yaml", ".json").replace(".yml", ".json")
    with open(json_output, "w") as f:
        json.dump(output_data, f, indent=2)
    
    print(f"  Total: {total_jobs} jobs | Filtered: {total_filtered} jobs")
    print(f"  Results saved to: {args.output}")


async def main():
    args = parse_args()
    
    if args.search:
        search_results_file(args.search)
        return
    
    print("\n" + "="*95)
    print("Bay Area AI/Tech Hiring Scraper")
    print("="*95)
    
    print(f"\nFilters:")
    print(f"  Location: {args.location if not args.remote_only else 'Remote only'}")
    print(f"  Include interns: {args.include_interns}")
    print(f"  Min level: {args.min_level}")
    print(f"  Dry run: {args.dry_run}")
    print(f"  Incremental: {args.incremental}")
    print(f"  Watch mode: {args.watch} (interval: {args.interval}s)")
    
    if args.watch:
        print(f"\nStarting watch mode - will rescrape every {args.interval} seconds")
        print("Press Ctrl+C to stop\n")
        run_watch_mode(args)
        return
    
    set_location_filter(args.location, args.remote_only)
    
    previous = load_previous_results() if args.incremental else {}
    
    companies_to_scrape = [
        {"name": name, "careers_url": url}
        for name, url in DEFAULT_COMPANIES.items()
        if not args.companies or name.lower() in [c.lower() for c in args.companies]
    ]
    
    if args.incremental and previous:
        zero_job_companies = {
            name.lower(): name 
            for name, info in previous.get("companies", {}).items()
            if info.get("count", 0) == 0
        }
        companies_to_scrape = [
            c for c in companies_to_scrape 
            if c["name"].lower() in zero_job_companies
        ]
        print(f"\nIncremental mode: scraping {len(companies_to_scrape)} companies with 0 jobs")
    
    if args.dry_run:
        print("\nDry run - testing API connections only")
        test_results = []
        for comp in tqdm(companies_to_scrape[:5], desc="Testing APIs"):
            company_key = get_company_key(comp["name"])
            jobs, api_name = try_all_apis(company_key)
            test_results.append({
                "company": comp["name"],
                "api": api_name or "none",
                "jobs_found": len(jobs)
            })
        print("\nAPI Test Results:")
        for r in test_results:
            print(f"  {r['company']}: {r['api']} - {r['jobs_found']} jobs")
        return
    
    print(f"\nScraping {len(companies_to_scrape)} companies...")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=random.choice(USER_AGENTS),
            viewport={"width": 1920, "height": 1080},
            locale="en-US"
        )
        page = await context.new_page()

        tasks = [scrape_company(page, comp["name"], comp["careers_url"]) for comp in companies_to_scrape]
        
        with tqdm(total=len(tasks), desc="Scraping", unit="company") as pbar:
            results = []
            for coro in asyncio.as_completed(tasks):
                result = await coro
                results.append(result)
                pbar.update(1)
                if isinstance(result, tuple):
                    company_name, jobs = result
                    print(f"  → {company_name}: {len(jobs)} jobs")

        await browser.close()

    all_jobs_by_company = defaultdict(list)
    for result in results:
        if isinstance(result, tuple):
            company_name, jobs = result
            all_jobs_by_company[company_name].extend(jobs)

    all_filtered = defaultdict(list)
    for company, jobs in all_jobs_by_company.items():
        filtered = filter_jobs(jobs, include_intern=args.include_interns)
        if filtered:
            all_filtered[company] = filtered[:50]
            if len(filtered) > 50:
                all_filtered[company + " _truncated"] = True
                all_filtered[company + " _total"] = len(filtered)

    total_jobs = sum(len(jobs) for jobs in all_jobs_by_company.values())
    total_filtered = sum(len(jobs) for jobs in all_filtered.values() if isinstance(jobs, list))
    sources = defaultdict(int)
    for jobs in all_jobs_by_company.values():
        for job in jobs:
            sources[job.get("source", "unknown")] += 1

    output_data = {
        "summary": {
            "total_jobs": total_jobs,
            "total_filtered": total_filtered,
            "companies_scraped": len(all_jobs_by_company),
            "companies_with_jobs": sum(1 for jobs in all_jobs_by_company.values() if jobs),
            "companies_with_filtered_jobs": sum(1 for jobs in all_filtered.values() if isinstance(jobs, list) and jobs),
            "filters": {
                "location": args.location if not args.remote_only else ["Remote only"],
                "remote_only": args.remote_only,
                "include_interns": args.include_interns,
                "ai_ml_keywords": "ai engineer|ml|machine learning|llm|agent|data scientist|research|platform|sre"
            },
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "sources": dict(sources)
        },
        "companies": {}
    }

    for company in sorted(all_jobs_by_company.keys()):
        jobs = all_jobs_by_company[company]
        filtered = all_filtered.get(company, [])
        output_data["companies"][company] = {
            "count": len(jobs),
            "ai_ml_count": len(filtered),
            "jobs": [format_job_for_yaml(job) for job in filtered]
        }
        if len(filtered) > 50:
            output_data["companies"][company]["truncated"] = True
            output_data["companies"][company]["total_available"] = len(filtered)

    save_previous_results(output_data)

    os.makedirs(os.path.dirname(args.output) or "data", exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        yaml.dump(output_data, f, default_flow_style=False, sort_keys=False, width=120, allow_unicode=True)
    
    json_output = args.output.replace(".yaml", ".json").replace(".yml", ".json")
    with open(json_output, "w") as f:
        json.dump(output_data, f, indent=2)

    print("\n" + "="*95)
    print("SCRAPING COMPLETE")
    print("="*95)
    print(f"\nTotal: {output_data['summary']['total_jobs']} jobs | Filtered: {output_data['summary']['total_filtered']} jobs")
    print(f"Companies: {output_data['summary']['companies_with_jobs']} with jobs | {output_data['summary']['companies_with_filtered_jobs']} with filtered jobs")
    print("\nTop Hiring Companies:")
    top_companies = sorted(
        [(c, d["ai_ml_count"]) for c, d in output_data["companies"].items() if d["ai_ml_count"] > 0],
        key=lambda x: -x[1]
    )[:15]
    for company, count in top_companies:
        print(f"  • {company}: {count} jobs")
    print(f"\nResults saved to: {args.output}")

if __name__ == "__main__":
    asyncio.run(main())
