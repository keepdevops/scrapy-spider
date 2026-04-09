#!/usr/bin/env python3
"""
Email notification system for job scraper results.
Sends email when new jobs are found or weekly digest.
"""

import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
import yaml
import json
import argparse

DIGEST_FILE = 'data/weekly_digest.json'

def load_config():
    config_path = os.environ.get('EMAIL_CONFIG', 'email_config.yaml')
    if os.path.exists(config_path):
        with open(config_path) as f:
            return yaml.safe_load(f)
    return {}

def load_previous_results():
    prev_path = 'data/previous_results.json'
    if os.path.exists(prev_path):
        with open(prev_path) as f:
            return json.load(f)
    return {}

def save_current_results(results):
    prev_path = 'data/previous_results.json'
    with open(prev_path, 'w') as f:
        json.dump(results, f, indent=2)

def load_digest_state():
    if os.path.exists(DIGEST_FILE):
        with open(DIGEST_FILE) as f:
            return json.load(f)
    return {'week_start': None, 'jobs_by_day': {}}

def save_digest_state(state):
    with open(DIGEST_FILE, 'w') as f:
        json.dump(state, f, indent=2)

def get_week_start():
    today = datetime.now()
    return today - timedelta(days=today.weekday())

def find_new_jobs(current_data, previous_data):
    if not previous_data:
        return current_data.get('companies', {}), "First run - all jobs are new!"
    
    prev_jobs = set()
    for company, info in previous_data.get('companies', {}).items():
        for job in info.get('jobs', []):
            prev_jobs.add(job.get('url', ''))
    
    new_jobs = {}
    for company, info in current_data.get('companies', {}).items():
        new_company_jobs = []
        for job in info.get('jobs', []):
            if job.get('url', '') not in prev_jobs:
                new_company_jobs.append(job)
        if new_company_jobs:
            new_jobs[company] = {'jobs': new_company_jobs, 'count': len(new_company_jobs)}
    
    return new_jobs, f"Found {sum(c.get('count', 0) for c in new_jobs.values())} new jobs!"

def format_daily_email(new_jobs, summary):
    total = sum(c.get('count', 0) for c in new_jobs.values())
    html = f"""
    <html>
    <body style="font-family: Arial, sans-serif; background: #f5f5f5; padding: 20px;">
        <div style="max-width: 600px; margin: 0 auto; background: white; border-radius: 8px; overflow: hidden;">
            <div style="background: #3b82f6; color: white; padding: 20px; text-align: center;">
                <h1 style="margin: 0;">🚀 {total} New Jobs</h1>
                <p style="margin: 10px 0 0;">{datetime.now().strftime('%Y-%m-%d')}</p>
            </div>
            <div style="padding: 20px;">
    """
    
    for company, info in sorted(new_jobs.items(), key=lambda x: -x[1].get('count', 0))[:15]:
        html += f"""
                <div style="margin: 15px 0; padding: 12px; background: #f8fafc; border-radius: 6px;">
                    <strong style="color: #3b82f6;">{company}</strong> ({info.get('count', 0)} jobs)
        """
        for job in info.get('jobs', [])[:3]:
            html += f"""
                    <div style="margin: 8px 0; padding-left: 10px; border-left: 2px solid #ddd;">
                        <a href="{job.get('url', '#')}" style="color: #2563eb;">{job.get('title', 'N/A')}</a>
                        <span style="color: #888; font-size: 12px;"> | {job.get('location', 'N/A')}</span>
                    </div>
            """
        html += "</div>"
    
    html += """
            </div>
            <div style="padding: 15px; background: #f5f5f5; text-align: center; color: #888; font-size: 12px;">
                AI/Tech Job Scraper
            </div>
        </div>
    </body>
    </html>
    """
    return html

def format_weekly_digest(daily_jobs, tracker_stats):
    html = f"""
    <html>
    <body style="font-family: Arial, sans-serif; background: #f5f5f5; padding: 20px;">
        <div style="max-width: 600px; margin: 0 auto; background: white; border-radius: 8px; overflow: hidden;">
            <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 25px; text-align: center;">
                <h1 style="margin: 0;">📊 Weekly Job Digest</h1>
                <p style="margin: 10px 0 0;">Week of {get_week_start().strftime('%b %d')} - {datetime.now().strftime('%b %d, %Y')}</p>
            </div>
            <div style="padding: 20px;">
                <div style="display: flex; gap: 15px; margin-bottom: 20px;">
                    <div style="flex: 1; padding: 15px; background: #f0f9ff; border-radius: 8px; text-align: center;">
                        <div style="font-size: 24px; font-weight: bold; color: #3b82f6;">{sum(len(d) for d in daily_jobs.values())}</div>
                        <div style="color: #666;">New Jobs</div>
                    </div>
                    <div style="flex: 1; padding: 15px; background: #f0fdf4; border-radius: 8px; text-align: center;">
                        <div style="font-size: 24px; font-weight: bold; color: #22c55e;">{tracker_stats.get('applied', 0)}</div>
                        <div style="color: #666;">Applied</div>
                    </div>
                    <div style="flex: 1; padding: 15px; background: #fef3c7; border-radius: 8px; text-align: center;">
                        <div style="font-size: 24px; font-weight: bold; color: #f59e0b;">{tracker_stats.get('saved', 0)}</div>
                        <div style="color: #666;">Saved</div>
                    </div>
                </div>
    """
    
    days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    today = datetime.now()
    week_dates = [(get_week_start() + timedelta(days=i)).strftime('%Y-%m-%d') for i in range(7)]
    
    html += "<h3 style='color: #333;'>Daily Breakdown</h3><div style='display: flex; gap: 8px; margin-bottom: 20px;'>"
    for i, date in enumerate(week_dates):
        count = len(daily_jobs.get(date, []))
        is_today = date == today.strftime('%Y-%m-%d')
        bg = '#e0e7ff' if is_today else '#f3f4f6'
        html += f"""
            <div style="flex: 1; padding: 10px; background: {bg}; border-radius: 6px; text-align: center;">
                <div style="font-weight: bold; color: #333;">{days[i]}</div>
                <div style="font-size: 18px; color: #3b82f6;">{count}</div>
            </div>
        """
    html += "</div>"
    
    all_new = []
    for jobs in daily_jobs.values():
        all_new.extend(jobs)
    
    if all_new:
        html += "<h3 style='color: #333;'>Top New Opportunities</h3>"
        by_company = {}
        for job in all_new:
            company = job.get('company', 'Unknown')
            if company not in by_company:
                by_company[company] = []
            by_company[company].append(job)
        
        for company, jobs in sorted(by_company.items(), key=lambda x: -len(x[1]))[:10]:
            html += f"""
                <div style="margin: 10px 0; padding: 12px; background: #f8fafc; border-radius: 6px;">
                    <strong>{company}</strong> ({len(jobs)} new)
            """
            for job in jobs[:2]:
                html += f"""
                    <div style="margin: 5px 0 5px 15px;">
                        <a href="{job.get('url', '#')}" style="color: #2563eb;">{job.get('title', 'N/A')}</a>
                    </div>
                """
            html += "</div>"
    
    html += """
            </div>
            <div style="padding: 15px; background: #f5f5f5; text-align: center; color: #888; font-size: 12px;">
                AI/Tech Job Scraper | Set up weekly digest in email_config.yaml
            </div>
        </div>
    </body>
    </html>
    """
    return html

def send_email(to_email, subject, html_content, config=None):
    if not config:
        config = load_config()
    
    if not config.get('smtp_host'):
        print("Email config not set. Skipping email send.")
        print(f"Subject: {subject}")
        return False
    
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = config.get('smtp_user', 'jobs@example.com')
        msg['To'] = to_email
        
        msg.attach(MIMEText(html_content, 'html'))
        
        with smtplib.SMTP(config['smtp_host'], config.get('smtp_port', 587)) as server:
            server.starttls()
            if config.get('smtp_user') and config.get('smtp_password'):
                server.login(config['smtp_user'], config['smtp_password'])
            server.send_message(msg)
        
        print(f"Email sent to {to_email}")
        return True
    except Exception as e:
        print(f"Failed to send email: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(description='Send job notification emails')
    parser.add_argument('--to', help='Recipient email')
    parser.add_argument('--results', default='data/results.yaml', help='Results file')
    parser.add_argument('--config', help='Email config file')
    parser.add_argument('--weekly', action='store_true', help='Send weekly digest instead of new jobs')
    parser.add_argument('--force', action='store_true', help='Force send even if not Monday')
    args = parser.parse_args()
    
    if args.config:
        os.environ['EMAIL_CONFIG'] = args.config
    
    config = load_config()
    
    if args.weekly:
        today = datetime.now()
        is_monday = today.weekday() == 0
        
        if not is_monday and not args.force:
            print(f"Not Monday ({today.strftime('%A')}). Use --force to send anyway.")
            return
        
        digest_state = load_digest_state()
        today_str = today.strftime('%Y-%m-%d')
        
        tracker_stats = {'saved': 0, 'applied': 0}
        try:
            sys.path.insert(0, os.path.dirname(__file__))
            from job_tracker import get_digest_stats
            tracker_stats = get_digest_stats()
        except:
            pass
        
        daily_jobs = digest_state.get('jobs_by_day', {})
        subject = f"📊 Weekly Digest: {sum(len(v) for v in daily_jobs.values())} new jobs"
        html = format_weekly_digest(daily_jobs, tracker_stats)
        
        os.makedirs('data', exist_ok=True)
        save_digest_state({'week_start': get_week_start().strftime('%Y-%m-%d'), 'jobs_by_day': {}})
        
        to_email = args.to or config.get('to_email')
        if not to_email:
            print("No recipient email set.")
            return
        
        send_email(to_email, subject, html, config)
        return
    
    if not os.path.exists(args.results):
        print(f"Results file not found: {args.results}")
        return
    
    with open(args.results) as f:
        if args.results.endswith('.json'):
            current_data = json.load(f)
        else:
            current_data = yaml.safe_load(f)
    
    previous_data = load_previous_results()
    new_jobs, message = find_new_jobs(current_data, previous_data)
    
    print(message)
    save_current_results(current_data)
    
    today_str = datetime.now().strftime('%Y-%m-%d')
    digest_state = load_digest_state()
    
    if digest_state.get('week_start') != get_week_start().strftime('%Y-%m-%d'):
        digest_state = {'week_start': get_week_start().strftime('%Y-%m-%d'), 'jobs_by_day': {}}
    
    flat_jobs = []
    for company, info in new_jobs.items():
        for job in info.get('jobs', []):
            flat_jobs.append({'company': company, **job})
    
    if today_str not in digest_state['jobs_by_day']:
        digest_state['jobs_by_day'][today_str] = []
    digest_state['jobs_by_day'][today_str].extend(flat_jobs)
    save_digest_state(digest_state)
    
    if not new_jobs:
        print("No new jobs to report.")
        return
    
    to_email = args.to or config.get('to_email')
    if not to_email:
        print("No recipient email set.")
        return
    
    summary = current_data.get('summary', {})
    subject = f"🚀 {sum(c.get('count', 0) for c in new_jobs.values())} New AI/Tech Jobs!"
    
    html_content = format_daily_email(new_jobs, summary)
    send_email(to_email, subject, html_content, config)

if __name__ == '__main__':
    main()
