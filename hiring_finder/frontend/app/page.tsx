'use client';

import { useState, useEffect, useMemo } from 'react';
import yaml from 'js-yaml';

interface Job {
  title: string;
  location: string;
  url: string;
  description: string;
  source: string;
}

interface CompanyJobs {
  count: number;
  ai_ml_count: number;
  jobs: Job[];
}

interface JobData {
  summary: {
    total_jobs: number;
    total_filtered: number;
    companies_scraped: number;
    companies_with_jobs: number;
    companies_with_filtered_jobs: number;
    generated_at: string;
    sources: Record<string, number>;
  };
  companies: Record<string, CompanyJobs>;
}

interface SavedJob {
  title: string;
  company: string;
  url: string;
  location: string;
}

export default function Home() {
  const [data, setData] = useState<JobData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [selectedCompany, setSelectedCompany] = useState<string>('');
  const [remoteOnly, setRemoteOnly] = useState(false);
  const [savedJobs, setSavedJobs] = useState<SavedJob[]>([]);
  const [showSaved, setShowSaved] = useState(false);

  useEffect(() => {
    const saved = localStorage.getItem('savedJobs');
    if (saved) {
      setSavedJobs(JSON.parse(saved));
    }

    fetch('/results.yaml')
      .then(res => res.text())
      .then(text => {
        const parsed = yaml.load(text) as JobData;
        setData(parsed);
        setLoading(false);
      })
      .catch(err => {
        setError('Failed to load job data. Run the scraper first.');
        setLoading(false);
      });
  }, []);

  const companies = useMemo(() => {
    if (!data) return [];
    return Object.keys(data.companies)
      .filter(c => !c.endsWith('_truncated') && !c.endsWith('_total'))
      .filter(c => data.companies[c]?.jobs?.length > 0)
      .sort((a, b) => {
        const aCount = data.companies[a]?.ai_ml_count || 0;
        const bCount = data.companies[b]?.ai_ml_count || 0;
        return bCount - aCount;
      });
  }, [data]);

  const filteredJobs = useMemo(() => {
    if (!data) return [];

    const results: { company: string; jobs: Job[] }[] = [];

    for (const company of companies) {
      if (selectedCompany && company !== selectedCompany) continue;

      const companyJobs = data.companies[company]?.jobs || [];
      const filtered = companyJobs.filter(job => {
        if (search) {
          const searchLower = search.toLowerCase();
          const matchesSearch =
            job.title.toLowerCase().includes(searchLower) ||
            job.description.toLowerCase().includes(searchLower);
          if (!matchesSearch) return false;
        }
        if (remoteOnly) {
          const locLower = job.location.toLowerCase();
          if (!locLower.includes('remote') && !locLower.includes('hybrid')) {
            return false;
          }
        }
        return true;
      });

      if (filtered.length > 0) {
        results.push({ company, jobs: filtered });
      }
    }

    return results;
  }, [data, companies, search, selectedCompany, remoteOnly]);

  const totalFiltered = useMemo(() => {
    return filteredJobs.reduce((sum, c) => sum + c.jobs.length, 0);
  }, [filteredJobs]);

  const toggleSaved = (job: Job, company: string) => {
    const exists = savedJobs.find(
      s => s.title === job.title && s.company === company
    );
    if (exists) {
      const updated = savedJobs.filter(
        s => !(s.title === job.title && s.company === company)
      );
      setSavedJobs(updated);
      localStorage.setItem('savedJobs', JSON.stringify(updated));
    } else {
      const updated = [
        ...savedJobs,
        { title: job.title, company, url: job.url, location: job.location }
      ];
      setSavedJobs(updated);
      localStorage.setItem('savedJobs', JSON.stringify(updated));
    }
  };

  const isSaved = (job: Job, company: string) => {
    return savedJobs.some(s => s.title === job.title && s.company === company);
  };

  const exportJobs = (format: 'json' | 'yaml' | 'csv') => {
    const jobs: { company: string; title: string; location: string; url: string }[] = [];
    for (const { company, jobs: companyJobs } of filteredJobs) {
      for (const job of companyJobs) {
        jobs.push({ company, ...job });
      }
    }

    let content: string;
    let filename: string;
    let type: string;

    if (format === 'json') {
      content = JSON.stringify(jobs, null, 2);
      filename = 'filtered_jobs.json';
      type = 'application/json';
    } else if (format === 'yaml') {
      content = yaml.dump(jobs);
      filename = 'filtered_jobs.yaml';
      type = 'text/yaml';
    } else {
      const header = 'Company,Title,Location,URL';
      const rows = jobs.map(j =>
        `"${j.company}","${j.title}","${j.location}","${j.url}"`
      );
      content = [header, ...rows].join('\n');
      filename = 'filtered_jobs.csv';
      type = 'text/csv';
    }

    const blob = new Blob([content], { type });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) {
    return (
      <div className="container" style={{ padding: '64px 24px', textAlign: 'center' }}>
        <div className="empty-state-icon">⏳</div>
        <div className="empty-state-title">Loading...</div>
        <p>Fetching job data</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="container" style={{ padding: '64px 24px', textAlign: 'center' }}>
        <div className="empty-state-icon">⚠️</div>
        <div className="empty-state-title">No Data Available</div>
        <p>{error}</p>
        <p style={{ marginTop: 16 }}>
          Run <code>python scrape_parallel.py</code> to scrape jobs
        </p>
      </div>
    );
  }

  return (
    <>
      <header className="header">
        <div className="container header-content">
          <div className="logo">
            <div className="logo-icon">💼</div>
            <span>Bay Area AI Jobs</span>
          </div>
          <div className="header-actions">
            <button className="btn" onClick={() => exportJobs('json')}>
              📥 Export JSON
            </button>
            <button className="btn" onClick={() => exportJobs('csv')}>
              📥 Export CSV
            </button>
            <button className="btn" onClick={() => setShowSaved(true)}>
              ⭐ Saved ({savedJobs.length})
            </button>
          </div>
        </div>
      </header>

      <div className="filters-bar">
        <div className="container">
          <div className="filters-grid">
            <div className="filter-group">
              <label className="filter-label">Search</label>
              <input
                type="text"
                className="filter-input"
                placeholder="Search jobs..."
                value={search}
                onChange={e => setSearch(e.target.value)}
              />
            </div>
            <div className="filter-group">
              <label className="filter-label">Company</label>
              <select
                className="filter-select"
                value={selectedCompany}
                onChange={e => setSelectedCompany(e.target.value)}
              >
                <option value="">All Companies</option>
                {companies.map(company => (
                  <option key={company} value={company}>
                    {company} ({data?.companies[company]?.ai_ml_count || 0})
                  </option>
                ))}
              </select>
            </div>
            <div className="filter-group" style={{ justifyContent: 'flex-end' }}>
              <label className="filter-checkbox">
                <input
                  type="checkbox"
                  checked={remoteOnly}
                  onChange={e => setRemoteOnly(e.target.checked)}
                />
                <span>Remote Only</span>
              </label>
            </div>
          </div>
        </div>
      </div>

      <div className="container">
        <div className="stats-bar">
          <div className="stats-grid">
            <div className="stat-item">
              <span>Total Jobs:</span>
              <span className="stat-value">{data?.summary.total_jobs || 0}</span>
            </div>
            <div className="stat-item">
              <span>Filtered:</span>
              <span className="stat-value">{totalFiltered}</span>
            </div>
            <div className="stat-item">
              <span>Companies:</span>
              <span className="stat-value">{data?.summary.companies_with_jobs || 0}</span>
            </div>
            <div className="stat-item">
              <span>Updated:</span>
              <span className="stat-value">{data?.summary.generated_at || 'N/A'}</span>
            </div>
          </div>
        </div>

        <div className="jobs-list">
          {filteredJobs.length === 0 ? (
            <div className="empty-state">
              <div className="empty-state-icon">🔍</div>
              <div className="empty-state-title">No Jobs Found</div>
              <p>Try adjusting your filters</p>
            </div>
          ) : (
            filteredJobs.map(({ company, jobs }) => (
              <div key={company} className="jobs-section">
                <div className="company-header">
                  <div className="company-name">{company}</div>
                  <div className="company-count">{jobs.length} jobs</div>
                </div>
                <div className="jobs-grid">
                  {jobs.map((job, idx) => (
                    <div key={idx} className="job-card">
                      <div className="job-header">
                        <div className="job-title">{job.title}</div>
                        <div className="job-actions">
                          <button
                            className={`job-btn ${isSaved(job, company) ? 'saved' : ''}`}
                            onClick={() => toggleSaved(job, company)}
                            title={isSaved(job, company) ? 'Remove from saved' : 'Save job'}
                          >
                            {isSaved(job, company) ? '★' : '☆'}
                          </button>
                          <a
                            href={job.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="job-btn"
                            title="Apply"
                          >
                            →
                          </a>
                        </div>
                      </div>
                      <div className="job-meta">
                        <span className="job-location">📍 {job.location}</span>
                        <span className="job-source">via {job.source}</span>
                      </div>
                      {job.description && (
                        <div className="job-description">{job.description}</div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      <footer className="footer">
        <div className="container">
          Bay Area AI/ML Job Scraper • Last updated: {data?.summary.generated_at}
        </div>
      </footer>

      {showSaved && (
        <div className="modal-overlay" onClick={() => setShowSaved(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title">⭐ Saved Jobs ({savedJobs.length})</div>
              <button className="modal-close" onClick={() => setShowSaved(false)}>×</button>
            </div>
            <div className="modal-body">
              {savedJobs.length === 0 ? (
                <div className="saved-empty">No saved jobs yet</div>
              ) : (
                <div className="saved-list">
                  {savedJobs.map((job, idx) => (
                    <div key={idx} className="saved-item">
                      <div className="saved-item-info">
                        <div className="saved-item-title">{job.title}</div>
                        <div className="saved-item-company">
                          {job.company} • {job.location}
                        </div>
                      </div>
                      <div className="saved-item-actions">
                        <a href={job.url} target="_blank" rel="noopener noreferrer" className="btn">
                          Apply
                        </a>
                        <button
                          className="btn"
                          onClick={() => toggleSaved({ ...job, source: '', description: '' } as Job, job.company)}
                        >
                          Remove
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
