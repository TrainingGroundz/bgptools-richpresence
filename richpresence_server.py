from flask import Flask, request
from flask_cors import CORS
from pypresence import Presence
import time
import requests
from bs4 import BeautifulSoup
import re
import ipaddress
from threading import Thread, Lock
from itertools import islice
from icmplib import ping, exceptions

# -----------------------------------------------------------------------------
# IMPORTANT: PASTE YOUR DISCORD APPLICATION'S CLIENT ID HERE!
# You can get this from the Discord Developer Portal.
# -----------------------------------------------------------------------------
CLIENT_ID = 'YOUR_CLIENT_ID_HERE'
# -----------------------------------------------------------------------------


rpc = None
start_time = int(time.time())

state_lock = Lock()
current_task = {'type': 'home', 'url': 'https://bgp.tools'}
last_url_processed = ''

app = Flask(__name__)
CORS(app)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.9',
    'Referer': 'https://bgp.tools/'
}


def format_tab(tab_raw):
    tab_map = {'overview': 'Overview', 'prefixes': 'Prefixes', 'connectivity': 'Connectivity', 'whois': 'Whois',
               'ix': 'Internet Exchange', 'dns': 'DNS', 'validation': 'Validation'}
    return tab_map.get(tab_raw.lower(), tab_raw.capitalize())


def get_ping_latency(ip_address, timeout=1):
    try:
        host = ping(ip_address, count=1, timeout=timeout)
        if host.is_alive:
            return f'{round(host.avg_rtt)}ms'
    except exceptions.SocketPermissionError:
        print('ERROR: No permission to ping. Try running as admin?')
        return None
    except Exception:
        return None
    return None


def extract_as_info(as_number):
    url = f'https://bgp.tools/as/{as_number}'
    try:
        response = requests.get(url, headers=HEADERS, timeout=5)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            if soup.title and soup.title.string:
                title_part = soup.title.string.split(' - ')[0]
                as_name_match = re.search(r'AS\d+\s+(.*)', title_part)
                if as_name_match:
                    return as_name_match.group(1).strip()
                return title_part
    except requests.exceptions.RequestException:
        return None
    return None


def extract_prefix_info(prefix):
    url = f'https://bgp.tools/prefix/{prefix}'
    prefix_name = prefix
    origin_details = 'Originated by Unknown'
    try:
        response = requests.get(url, headers=HEADERS, timeout=5)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            name_tag = soup.select_one('p#network-name')
            if name_tag:
                prefix_name = name_tag.get_text(strip=True)

            origin_tag = soup.select_one('p#network-number')
            as_number, as_name = None, None
            if origin_tag:
                as_number_tag = origin_tag.select_one('a[href^="/as/"]')
                if as_number_tag:
                    as_number = as_number_tag.get_text(strip=True)
                for strong_tag in origin_tag.find_all('strong'):
                    if not strong_tag.find('a'):
                        as_name = strong_tag.get_text(strip=True)
                        break
            if as_number and as_name:
                origin_details = f'Originated by {as_number} {as_name}'
            elif as_number:
                origin_details = f'Originated by {as_number}'
    except requests.exceptions.RequestException:
        pass
    return prefix_name, origin_details


def extract_ixp_nexthop_info(nexthop_value):
    url = f'https://bgp.tools/ixp-nexthop/{nexthop_value}'
    details_line = 'IXP Next Hop Details'
    state_line = 'Looking up IXP data...'
    try:
        response = requests.get(url, headers=HEADERS, timeout=5)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')

            page_title = 'Route Server Debugger'
            if soup.title and soup.title.string:
                page_title = soup.title.string.split(' - ')[0].strip()

            p_tag = soup.select_one('div#search-container p')
            if p_tag:
                p_text_raw = p_tag.get_text(strip=True)
                match = re.search(r'"(.*?)"', p_text_raw)
                if match:
                    ixp_name = match.group(1)
                    details_line = f'{page_title} • {ixp_name}'
                    text_to_remove = f' on "{ixp_name}" route servers'
                    state_line = p_text_raw.replace(text_to_remove, '')
                else:
                    details_line = page_title
                    state_line = p_text_raw
            else:
                state_line = 'Details not found.'
    except requests.exceptions.RequestException:
        state_line = 'Failed to load details.'
    return details_line, state_line


def extract_rir_owner_info(owner_value):
    url = f'https://bgp.tools/rir-owner/{owner_value}'
    details_line = 'Looking up RIR owner...'
    state_line = 'Please wait.'
    try:
        response = requests.get(url, headers=HEADERS, timeout=5)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')

            h1_tag = soup.select_one('h1')
            if h1_tag:
                details_line = h1_tag.get_text(strip=True)
            else:
                details_line = owner_value.replace('%20', ' ')

            asn_header = soup.find('h2', string='ASNs')
            if asn_header:
                table_container = asn_header.find_next_sibling('div')
                if table_container:
                    asn_table = table_container.find('table')
                    if asn_table:
                        all_rows = asn_table.select('tbody tr')
                        if len(all_rows) > 1:
                            first_data_row = all_rows[1]
                            cells = first_data_row.find_all('td')

                            if len(cells) >= 3:
                                asn = cells[1].get_text(strip=True)
                                description = cells[2].get_text(strip=True)
                                state_line = f'Primary ASN: {asn} . {description}'
                            else:
                                state_line = 'Unexpected ASN data format.'
                        else:
                            state_line = 'No ASNs listed in the table.'
                    else:
                        state_line = 'ASN table not found.'
                else:
                    state_line = 'Table container not found.'
            else:
                state_line = 'ASNs section not found on page.'

    except requests.exceptions.RequestException:
        details_line = 'Error'
        state_line = 'Failed to load RIR data.'

    return details_line, state_line


def rpc_worker_thread():
    global last_url_processed

    while True:
        with state_lock:
            task = current_task.copy()
            task_url = task.get('url', '')

        try:
            if task['type'] == 'home':
                if task_url != last_url_processed:
                    rpc.update(details='Browsing BGP.tools', state='Homepage', start=start_time,
                               large_image='logo', large_text='BGP.tools Rich Presence')
                    last_url_processed = task_url

            elif task['type'] == 'as':
                if 'as_name' not in task:
                    as_name = extract_as_info(task['value'])
                    task['as_name'] = as_name
                    with state_lock: current_task.update(task)
                as_name = task.get('as_name')
                details_line = f'{as_name}' if as_name else f"AS{task['value']}"
                state_line = f"AS{task['value']} • {task['tab']}"
                rpc.update(details=details_line, state=state_line, start=start_time, large_image='logo',
                           large_text='BGP.tools Rich Presence')
                last_url_processed = task_url

            elif task['type'] == 'prefix':
                prefix_str = task['value']
                if 'prefix_name' not in task:
                    prefix_name, origin_details = extract_prefix_info(prefix_str)
                    task['prefix_name'] = prefix_name
                    task['origin_details'] = origin_details
                    with state_lock: current_task.update(task)
                prefix_name = task.get('prefix_name', prefix_str)
                origin_details = task.get('origin_details', 'Originated by Unknown')
                ping_latency_str = ' (pinging...)'
                try:
                    network = ipaddress.ip_network(prefix_str, strict=False)
                    hosts_to_try = islice(network.hosts(), 5)
                    latency = None
                    for host in hosts_to_try:
                        latency = get_ping_latency(str(host))
                        if latency: break
                    ping_latency_str = f'{latency}' if latency else ' (timeout)'
                except ValueError:
                    ping_latency_str = ''
                details_line = f'Prefix {prefix_name} • {ping_latency_str}'
                state_line = f"{origin_details} • {task['tab']}"
                rpc.update(details=details_line, state=state_line, start=start_time, large_image='logo',
                           large_text='BGP.tools Rich Presence')
                last_url_processed = task_url

            elif task['type'] == 'ixp-nexthop':
                if 'details_line' not in task:
                    details_line, state_line = extract_ixp_nexthop_info(task['value'])
                    task['details_line'] = details_line
                    task['state_line'] = state_line
                    with state_lock: current_task.update(task)
                details = task.get('details_line')
                state = task.get('state_line')
                rpc.update(details=details, state=state, start=start_time, large_image='logo',
                           large_text='BGP.tools Rich Presence')
                last_url_processed = task_url

            elif task['type'] == 'rir-owner':
                if 'details_line' not in task:
                    details_line, state_line = extract_rir_owner_info(task['value'])
                    task['details_line'] = details_line
                    task['state_line'] = state_line
                    with state_lock: current_task.update(task)
                details = task.get('details_line')
                state = task.get('state_line')
                rpc.update(details=details, state=state, start=start_time, large_image='logo',
                           large_text='BGP.tools Rich Presence')
                last_url_processed = task_url

        except Exception as e:
            print(f'Oops, an error occurred in the worker thread: {e}')

        time.sleep(4)


@app.route('/update_url', methods=['POST'])
def update_url():
    global current_task
    if not rpc: return 'RPC not connected', 503

    data = request.get_json()
    url = data.get('url', '')
    if not url: return 'Bad Request', 400

    with state_lock:
        current_base_url = current_task.get('url', '').split('#')[0]
        new_base_url = url.split('#')[0]

        if current_base_url == new_base_url:
            tab_raw = url.split('#')[-1] if '#' in url else ''
            current_task['tab'] = format_tab(tab_raw) if tab_raw else 'Overview'
            current_task['url'] = url
            return 'OK', 200

    new_task = {}
    tab_raw = url.split('#')[-1] if '#' in url else ''
    tab_name = 'Details'

    if url.rstrip('/') == 'https://bgp.tools':
        new_task = {'type': 'home'}
    elif '/as/' in url:
        new_task = {'type': 'as', 'value': url.split('/as/')[-1].split('#')[0],
                    'tab': format_tab(tab_raw) if tab_raw else 'Overview'}
    elif '/prefix/' in url:
        new_task = {'type': 'prefix', 'value': url.split('/prefix/')[-1].split('#')[0],
                    'tab': format_tab(tab_raw) if tab_raw else 'Overview'}
    elif '/ixp-nexthop/' in url:
        new_task = {'type': 'ixp-nexthop', 'value': url.split('/ixp-nexthop/')[-1].split('#')[0], 'tab': tab_name}
    elif '/rir-owner/' in url:
        new_task = {'type': 'rir-owner', 'value': url.split('/rir-owner/')[-1].split('#')[0], 'tab': tab_name}

    if new_task:
        with state_lock:
            new_task['url'] = url
            current_task = new_task

    return 'OK', 200


if __name__ == '__main__':
    try:
        rpc = Presence(CLIENT_ID)
        rpc.connect()
        print('Connected to Discord! All good.')

        worker = Thread(target=rpc_worker_thread, daemon=True)
        worker.start()

        app.run(host='127.0.0.1', port=5000)

    except Exception as e:
        print(f'Whoops, failed to start. Error: {e}')
