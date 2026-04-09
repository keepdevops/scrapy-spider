#!/usr/bin/env python3
"""
Apply tracking and saved searches for job scraper.
Uses SQLite for persistence.
"""

import os
import sqlite3
import json
import yaml
import argparse
from datetime import datetime
from pathlib import Path

DB_PATH = os.path.expanduser("~/.hiring_finder/jobs.db")

def get_db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS saved_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company TEXT NOT NULL,
            title TEXT NOT NULL,
            url TEXT UNIQUE NOT NULL,
            location TEXT,
            seniority TEXT,
            role TEXT,
            tags TEXT,
            saved_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS applied_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company TEXT NOT NULL,
            title TEXT NOT NULL,
            url TEXT UNIQUE NOT NULL,
            location TEXT,
            applied_at TEXT DEFAULT CURRENT_TIMESTAMP,
            notes TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS archived_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company TEXT NOT NULL,
            title TEXT NOT NULL,
            url TEXT UNIQUE NOT NULL,
            location TEXT,
            archived_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS saved_searches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            keywords TEXT NOT NULL,
            companies TEXT,
            locations TEXT,
            seniority TEXT,
            remote_only INTEGER DEFAULT 0,
            notify INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            last_run TEXT
        )
    """)
    conn.commit()
    return conn

def save_job(company: str, title: str, url: str, location: str = "", 
              seniority: str = "", role: str = "", tags: str = ""):
    conn = init_db()
    c = conn.cursor()
    role_json = json.dumps(role) if isinstance(role, list) else role
    tags_json = json.dumps(tags) if isinstance(tags, list) else tags
    try:
        c.execute("""
            INSERT INTO saved_jobs (company, title, url, location, seniority, role, tags)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (company, title, url, location, seniority, role_json, tags_json))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False

def remove_saved(url: str):
    conn = init_db()
    c = conn.cursor()
    c.execute("DELETE FROM saved_jobs WHERE url = ?", (url,))
    conn.commit()
    return c.rowcount > 0

def get_saved_jobs():
    conn = init_db()
    c = conn.cursor()
    c.execute("SELECT * FROM saved_jobs ORDER BY saved_at DESC")
    return [dict(row) for row in c.fetchall()]

def apply_job(company: str, title: str, url: str, location: str = "", notes: str = ""):
    conn = init_db()
    c = conn.cursor()
    try:
        c.execute("""
            INSERT INTO applied_jobs (company, title, url, location, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (company, title, url, location, notes))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        c.execute("UPDATE applied_jobs SET applied_at = CURRENT_TIMESTAMP WHERE url = ?", (url,))
        conn.commit()
        return True

def unapply_job(url: str):
    conn = init_db()
    c = conn.cursor()
    c.execute("DELETE FROM applied_jobs WHERE url = ?", (url,))
    conn.commit()
    return c.rowcount > 0

def get_applied_jobs():
    conn = init_db()
    c = conn.cursor()
    c.execute("SELECT * FROM applied_jobs ORDER BY applied_at DESC")
    return [dict(row) for row in c.fetchall()]

def archive_job(company: str, title: str, url: str, location: str = ""):
    conn = init_db()
    c = conn.cursor()
    try:
        c.execute("""
            INSERT INTO archived_jobs (company, title, url, location)
            VALUES (?, ?, ?, ?)
        """, (company, title, url, location))
        c.execute("DELETE FROM saved_jobs WHERE url = ?", (url,))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False

def get_archived_jobs():
    conn = init_db()
    c = conn.cursor()
    c.execute("SELECT * FROM archived_jobs ORDER BY archived_at DESC")
    return [dict(row) for row in c.fetchall()]

def add_search(name: str, keywords: list, companies: list = None,
               locations: list = None, seniority: str = None, 
               remote_only: bool = False, notify: bool = True):
    conn = init_db()
    c = conn.cursor()
    c.execute("""
        INSERT INTO saved_searches (name, keywords, companies, locations, seniority, remote_only, notify)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (name, json.dumps(keywords), json.dumps(companies or []),
          json.dumps(locations or []), seniority, int(remote_only), int(notify)))
    conn.commit()
    return c.lastrowid

def get_searches():
    conn = init_db()
    c = conn.cursor()
    c.execute("SELECT * FROM saved_searches ORDER BY created_at DESC")
    searches = []
    for row in c.fetchall():
        s = dict(row)
        s['keywords'] = json.loads(s['keywords'])
        s['companies'] = json.loads(s['companies'])
        s['locations'] = json.loads(s['locations'])
        searches.append(s)
    return searches

def remove_search(search_id: int):
    conn = init_db()
    c = conn.cursor()
    c.execute("DELETE FROM saved_searches WHERE id = ?", (search_id,))
    conn.commit()
    return c.rowcount > 0

def run_search(search: dict, all_jobs: dict) -> list:
    results = []
    keywords = search.get('keywords', [])
    companies = search.get('companies', [])
    locations = search.get('locations', [])
    seniority = search.get('seniority')
    remote_only = search.get('remote_only', 0)
    
    for company, data in all_jobs.get('companies', {}).items():
        if companies and company not in companies:
            continue
        for job in data.get('jobs', []):
            title = job.get('title', '').lower()
            desc = job.get('description', '').lower()
            location = job.get('location', '').lower()
            
            if not any(kw.lower() in title or kw.lower() in desc for kw in keywords):
                continue
            
            if seniority and job.get('seniority') != seniority:
                continue
            
            if remote_only and 'remote' not in location and 'hybrid' not in location:
                continue
            
            if locations:
                if not any(loc.lower() in location for loc in locations):
                    continue
            
            results.append({
                'company': company,
                **job
            })
    
    return results

def get_digest_stats():
    conn = init_db()
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) as count FROM saved_jobs")
    saved = c.fetchone()['count']
    
    c.execute("SELECT COUNT(*) as count FROM applied_jobs")
    applied = c.fetchone()['count']
    
    c.execute("SELECT COUNT(*) as count FROM archived_jobs")
    archived = c.fetchone()['count']
    
    c.execute("SELECT COUNT(*) as count FROM saved_searches")
    searches = c.fetchone()['count']
    
    c.execute("SELECT applied_at, COUNT(*) as count FROM applied_jobs GROUP BY DATE(applied_at) ORDER BY applied_at DESC LIMIT 7")
    weekly = [{'date': row['applied_at'], 'count': row['count']} for row in c.fetchall()]
    
    return {
        'saved': saved,
        'applied': applied,
        'archived': archived,
        'searches': searches,
        'weekly_applications': weekly
    }

def print_status():
    stats = get_digest_stats()
    print("\n📊 Job Tracker Status")
    print("="*40)
    print(f"  ⭐ Saved: {stats['saved']}")
    print(f"  ✅ Applied: {stats['applied']}")
    print(f"  📦 Archived: {stats['archived']}")
    print(f"  🔔 Saved Searches: {stats['searches']}")
    print("\nRecent Applications:")
    for week in stats['weekly_applications'][:5]:
        print(f"  {week['date']}: {week['count']} applications")

def main():
    parser = argparse.ArgumentParser(description="Job Tracker")
    subparsers = parser.add_subparsers(dest='command', help='Commands')
    
    status_parser = subparsers.add_parser('status', help='Show status')
    list_parser = subparsers.add_parser('list', help='List saved jobs')
    applied_parser = subparsers.add_parser('applied', help='List applied jobs')
    searches_parser = subparsers.add_parser('searches', help='List saved searches')
    
    add_search_parser = subparsers.add_parser('add-search', help='Add saved search')
    add_search_parser.add_argument('--name', '-n', required=True, help='Search name')
    add_search_parser.add_argument('--keywords', '-k', nargs='+', required=True, help='Keywords')
    add_search_parser.add_argument('--companies', '-c', nargs='*', help='Companies')
    add_search_parser.add_argument('--locations', '-l', nargs='*', help='Locations')
    add_search_parser.add_argument('--seniority', '-s', choices=['junior', 'mid', 'senior'])
    add_search_parser.add_argument('--remote-only', '-r', action='store_true')
    
    run_parser = subparsers.add_parser('run-searches', help='Run saved searches against results')
    run_parser.add_argument('--results', '-r', default='data/results.yaml', help='Results file')
    
    args = parser.parse_args()
    
    if args.command == 'status':
        print_status()
    elif args.command == 'list':
        jobs = get_saved_jobs()
        if not jobs:
            print("No saved jobs.")
        for job in jobs:
            print(f"\n[{job['company']}] {job['title']}")
            print(f"  {job['location']} | {job['seniority']}")
            print(f"  {job['url']}")
    elif args.command == 'applied':
        jobs = get_applied_jobs()
        if not jobs:
            print("No applications recorded.")
        for job in jobs:
            print(f"\n[{job['company']}] {job['title']} - {job['applied_at']}")
            if job['notes']:
                print(f"  Notes: {job['notes']}")
    elif args.command == 'searches':
        searches = get_searches()
        if not searches:
            print("No saved searches.")
        for s in searches:
            print(f"\n[{s['id']}] {s['name']}")
            print(f"  Keywords: {', '.join(s['keywords'])}")
            print(f"  Notify: {'Yes' if s['notify'] else 'No'}")
    elif args.command == 'add-search':
        add_search(args.name, args.keywords, args.companies, 
                   args.locations, args.seniority, args.remote_only)
        print(f"Added search: {args.name}")
    elif args.command == 'run-searches':
        import yaml
        if os.path.exists(args.results):
            with open(args.results) as f:
                results = yaml.safe_load(f)
        else:
            print(f"Results file not found: {args.results}")
            return
        
        searches = get_searches()
        if not searches:
            print("No saved searches. Add one with: python job_tracker.py add-search --name 'ML Jobs' --keywords ml ai engineer")
            return
        
        all_results = []
        for search in searches:
            matches = run_search(search, results)
            if matches:
                all_results.extend(matches)
        
        if all_results:
            print(f"\n🔔 Found {len(all_results)} matching jobs from saved searches:\n")
            for job in all_results[:20]:
                print(f"[{job['company']}] {job['title']}")
                print(f"  {job['location']} | {job.get('seniority', 'N/A')}")
                print(f"  {job['url']}\n")
        else:
            print("No new matches found.")
    else:
        parser.print_help()

if __name__ == '__main__':
    main()
