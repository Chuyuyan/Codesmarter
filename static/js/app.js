// Note: auth.js is loaded before this script in index.html
// TokenManager, apiCall, and API_BASE should be available from window
// Don't redeclare API_BASE - use the one from auth.js

// Check authentication on page load
document.addEventListener('DOMContentLoaded', () => {
    console.log('[app] DOMContentLoaded - Starting auth check');
    console.log('[app] Document ready state:', document.readyState);
    // Wait for TokenManager and apiCall to be available
    setTimeout(() => {
        console.log('[app] Running checkAuthStatus after delay');
        checkAuthStatus();
        setupAuthUI();
    }, 500);
});

// Also check when window loads (in case DOMContentLoaded already fired)
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        console.log('[app] DOM was loading, added listener');
        setTimeout(() => {
            console.log('[app] Running checkAuthStatus from loading state');
            checkAuthStatus();
        }, 500);
    });
} else {
    // DOM already loaded
    console.log('[app] DOM already loaded, running checkAuthStatus immediately');
    setTimeout(() => {
        console.log('[app] Running checkAuthStatus from ready state');
        checkAuthStatus();
    }, 500);
}

function checkAuthStatus() {
    console.log('[app] checkAuthStatus called');
    
    // Get current path to check if we're on a public page
    const currentPath = window.location.pathname;
    const publicPages = ['/', '/login', '/register', '/forgot-password', '/reset-password'];
    const isPublicPage = publicPages.includes(currentPath);
    const isDashboard = currentPath === '/dashboard';
    
    console.log('[app] Current path:', currentPath, 'isPublicPage:', isPublicPage, 'isDashboard:', isDashboard);
    
    // Wait for both TokenManager and apiCall to be available
    if (typeof TokenManager === 'undefined' || typeof apiCall === 'undefined') {
        console.log('[app] Waiting for TokenManager or apiCall, retrying...', {
            hasTokenManager: typeof TokenManager !== 'undefined',
            hasApiCall: typeof apiCall !== 'undefined'
        });
        setTimeout(checkAuthStatus, 100);
        return;
    }
    
    const hasToken = TokenManager.isAuthenticated();
    console.log('[app] Token check:', { hasToken, token: hasToken ? 'exists' : 'missing' });
    
    if (hasToken) {
        const token = TokenManager.getToken();
        console.log('[app] Token found, verifying with /auth/me');
        console.log('[app] Token (first 20 chars):', token ? token.substring(0, 20) + '...' : 'null');
        
        // Verify token is still valid
        apiCall('/auth/me').then(result => {
            console.log('[app] /auth/me response status:', result.status);
            console.log('[app] /auth/me response ok:', result.ok);
            console.log('[app] /auth/me response data:', result.data);
            
            if (result.ok && result.data && result.data.ok) {
                console.log('[app] Auth verified, user:', result.data.user);
                console.log('[app] Calling updateAuthUI...');
                updateAuthUI(result.data.user);
                console.log('[app] updateAuthUI completed');
                
                // If on login/register page and authenticated, redirect to dashboard
                if (isPublicPage && currentPath !== '/') {
                    console.log('[app] Authenticated user on public page, redirecting to dashboard');
                    window.location.href = '/dashboard';
                }
            } else {
                console.warn('[app] Token invalid, clearing');
                console.warn('[app] Response details:', {
                    ok: result.ok,
                    status: result.status,
                    data: result.data,
                    error: result.error
                });
                // Token invalid, clear it
                TokenManager.removeToken();
                const authButtons = document.getElementById('authButtons');
                if (authButtons) {
                    authButtons.style.display = 'none';
                }
                // Redirect to landing page if on dashboard, or login if on other protected pages
                if (isDashboard) {
                    console.log('[app] Token invalid on dashboard, redirecting to landing');
                    window.location.href = '/';
                } else if (!isPublicPage) {
                    console.log('[app] Token invalid, redirecting to login');
                    window.location.href = '/login';
                }
            }
        }).catch((error) => {
            console.error('[app] Error checking auth:', error);
            console.error('[app] Error stack:', error.stack);
            // Error checking auth - clear token and redirect
            TokenManager.removeToken();
            const authButtons = document.getElementById('authButtons');
            if (authButtons) {
                authButtons.style.display = 'none';
            }
            // Redirect to landing page if on dashboard, or login if on other protected pages
            if (isDashboard) {
                console.log('[app] Auth check error on dashboard, redirecting to landing');
                window.location.href = '/';
            } else if (!isPublicPage) {
                console.log('[app] Auth check error, redirecting to login');
                window.location.href = '/login';
            }
        });
    } else {
        console.log('[app] No token found');
        // Not authenticated - redirect to landing if on dashboard, or login if on other protected pages
        if (isDashboard) {
            console.log('[app] No token on dashboard, redirecting to landing');
            window.location.href = '/';
            return; // Stop execution, redirecting
        } else if (!isPublicPage) {
            console.log('[app] No token, redirecting to login');
            window.location.href = '/login';
            return; // Stop execution, redirecting
        }
        // On public page, just hide auth buttons
        const authButtons = document.getElementById('authButtons');
        if (authButtons) {
            authButtons.style.display = 'none';
        }
    }
}

function setupAuthUI() {
    // Setup logout button in navbar
    const logoutBtn = document.getElementById('logoutBtn');
    
    function handleLogout() {
        if (typeof TokenManager !== 'undefined') {
            TokenManager.removeToken();
        }
        window.location.href = '/login';
    }
    
    if (logoutBtn) {
        logoutBtn.addEventListener('click', handleLogout);
    }
}

function updateAuthUI(user) {
    console.log('[app] updateAuthUI called with user:', user);
    
    // Update navbar auth buttons - show My Account and Logout
    const authButtons = document.getElementById('authButtons');
    console.log('[app] authButtons element:', authButtons);
    console.log('[app] authButtons before change - display:', authButtons ? window.getComputedStyle(authButtons).display : 'N/A');
    
    if (authButtons) {
        console.log('[app] Setting authButtons display to flex...');
        // Force remove inline style that might be hiding it
        authButtons.removeAttribute('style');
        // Set display to flex with all necessary styles
        authButtons.style.cssText = 'display: flex !important; gap: 12px; align-items: center;';
        console.log('[app] Auth buttons display set. Computed style:', window.getComputedStyle(authButtons).display);
        console.log('[app] Auth buttons innerHTML:', authButtons.innerHTML);
        console.log('[app] Auth buttons children count:', authButtons.children.length);
        
        // Also check if buttons inside are visible
        const accountBtn = authButtons.querySelector('a[href="/account"]');
        const logoutBtn = authButtons.querySelector('#logoutBtn');
        console.log('[app] Account button:', accountBtn);
        console.log('[app] Logout button:', logoutBtn);
    } else {
        console.error('[app] authButtons element not found!');
        const navbarRight = document.querySelector('.navbar-right');
        console.error('[app] navbar-right element:', navbarRight);
        console.error('[app] navbar-right innerHTML:', navbarRight?.innerHTML);
    }
    
    // Legacy auth status bar removed - using top navbar instead
}

// Helper function to get auth headers
function getAuthHeaders() {
    const headers = {
        'Content-Type': 'application/json'
    };
    
    if (typeof TokenManager !== 'undefined' && TokenManager.isAuthenticated()) {
        headers['Authorization'] = `Bearer ${TokenManager.getToken()}`;
    }
    
    return headers;
}

// Export for use in other scripts
window.getAuthHeaders = getAuthHeaders;

// After any successful indexing, drop the repository path into the search and
// chat sections so the next step is one click away.
function fillRepoPath(path) {
    if (!path) return;
    ['search-repo-dir', 'chat-repo-dir'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.value = path;
    });
}

// Helper function to show status messages
function showStatus(elementId, message, type) {
    const statusEl = document.getElementById(elementId);
    statusEl.textContent = message;
    statusEl.className = `status ${type}`;
    statusEl.style.display = 'block';
}

// Helper function to hide status
function hideStatus(elementId) {
    const statusEl = document.getElementById(elementId);
    statusEl.style.display = 'none';
}

// Tab switching
document.addEventListener('DOMContentLoaded', () => {
    const tabButtons = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    
    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const targetTab = btn.getAttribute('data-tab');
            
            // Update buttons
            tabButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            // Update content
            tabContents.forEach(c => {
                c.classList.remove('active');
                c.style.display = 'none';
            });
            
            const targetContent = document.getElementById(`${targetTab}-tab`);
            if (targetContent) {
                targetContent.classList.add('active');
                targetContent.style.display = 'block';
            }
        });
    });
    
    // Initialize Git URL tab handler
    const cloneBtn = document.getElementById('clone-btn');
    if (cloneBtn) {
        cloneBtn.addEventListener('click', handleCloneAndIndex);
    }
});

// Clone and index Git repository
async function handleCloneAndIndex() {
    const gitUrl = document.getElementById('git-url').value.trim();
    const repoName = document.getElementById('git-repo-name').value.trim();
    const branch = document.getElementById('git-branch').value.trim();
    const token = document.getElementById('git-token').value.trim();
    
    if (!gitUrl) {
        showStatus('clone-status', 'Please enter a Git repository URL', 'error');
        return;
    }
    
    // Basic URL validation
    const urlPattern = /^(https?:\/\/|git@|git:\/\/)/i;
    if (!urlPattern.test(gitUrl)) {
        showStatus('clone-status', 'Invalid Git URL format. Use https://github.com/user/repo or git@github.com:user/repo.git', 'error');
        return;
    }
    
    const btn = document.getElementById('clone-btn');
    btn.disabled = true;
    showStatus('clone-status', 'Cloning repository... This may take a few minutes.', 'loading');
    
    try {
        const apiBase = (typeof API_BASE !== 'undefined' && API_BASE) ? API_BASE : '';
        const endpoint = apiBase ? `${apiBase}/clone_and_index` : '/clone_and_index';
        
        const payload = {
            git_url: gitUrl,
            repo_name: repoName || undefined,
            branch: branch || undefined,
            token: token || undefined
        };
        
        // Remove undefined fields
        Object.keys(payload).forEach(key => payload[key] === undefined && delete payload[key]);
        
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: {
                ...getAuthHeaders(),
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        
        if (data.ok) {
            showStatus('clone-status', 
                `Successfully cloned and indexed! Found ${data.chunks} chunks. Repository: ${data.repo_name || data.repo_id}`, 
                'success');
            fillRepoPath(data.cloned_path);
            // Clear inputs
            document.getElementById('git-url').value = '';
            document.getElementById('git-repo-name').value = '';
            document.getElementById('git-branch').value = '';
            document.getElementById('git-token').value = '';
        } else {
            let errorMsg = data.error || 'Unknown error';
            if (errorMsg.includes('Authentication failed')) {
                errorMsg = 'Authentication failed. Please check your Git URL and token (for private repositories).';
            } else if (errorMsg.includes('Repository not found')) {
                errorMsg = 'Repository not found. Please check the URL and ensure the repository exists.';
            } else if (errorMsg.includes('Git is not installed')) {
                errorMsg = 'Git is not installed on the server. Please contact the administrator.';
            }
            showStatus('clone-status', `Error: ${errorMsg}`, 'error');
        }
    } catch (error) {
        showStatus('clone-status', `Network error: ${error.message}`, 'error');
    } finally {
        btn.disabled = false;
    }
}

// Upload and index
document.getElementById('upload-btn').addEventListener('click', async () => {
    const fileInput = document.getElementById('repo-file');
    const repoName = document.getElementById('repo-name').value.trim();
    
    if (!fileInput.files || fileInput.files.length === 0) {
        showStatus('upload-status', 'Please select a ZIP file', 'error');
        return;
    }
    
    const file = fileInput.files[0];
    if (!file.name.toLowerCase().endsWith('.zip')) {
        showStatus('upload-status', 'Please upload a ZIP file. Compress your folder first.', 'error');
        return;
    }
    
    // Check file size (limit to 100MB)
    const maxSize = 100 * 1024 * 1024; // 100MB
    if (file.size > maxSize) {
        showStatus('upload-status', 'File too large. Maximum size is 100MB. Please compress your folder more or remove large files.', 'error');
        return;
    }
    
    const btn = document.getElementById('upload-btn');
    btn.disabled = true;
    showStatus('upload-status', 'Uploading and indexing... This may take a few minutes.', 'loading');
    
    try {
        const apiBase = (typeof API_BASE !== 'undefined' && API_BASE) ? API_BASE : '';
        const endpoint = apiBase ? `${apiBase}/upload_and_index` : '/upload_and_index';
        
        const formData = new FormData();
        formData.append('file', file);
        if (repoName) {
            formData.append('repo_name', repoName);
        }
        
        const headers = getAuthHeaders();
        // Don't set Content-Type for FormData, browser will set it with boundary
        delete headers['Content-Type'];
        
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: headers,
            body: formData
        });
        
        const data = await response.json();
        
        if (data.ok) {
            showStatus('upload-status', 
                `Successfully uploaded and indexed! Found ${data.chunks} chunks. Repository: ${data.repo_name || data.repo_id}`, 
                'success');
            fillRepoPath(data.repo_path);
            // Clear file input
            fileInput.value = '';
            document.getElementById('repo-name').value = '';
        } else {
            showStatus('upload-status', `Error: ${data.error}`, 'error');
        }
    } catch (error) {
        showStatus('upload-status', `Network error: ${error.message}`, 'error');
    } finally {
        btn.disabled = false;
    }
});

// Index repository (path method)
document.getElementById('index-btn').addEventListener('click', async () => {
    const repoDir = document.getElementById('repo-dir').value.trim();
    if (!repoDir) {
        showStatus('index-status', 'Please enter a repository path', 'error');
        return;
    }

    const btn = document.getElementById('index-btn');
    btn.disabled = true;
    showStatus('index-status', 'Indexing repository... This may take a few minutes.', 'loading');

    try {
        // Use relative path if API_BASE is empty (same origin), otherwise use full URL
        const apiBase = (typeof API_BASE !== 'undefined' && API_BASE) ? API_BASE : '';
        const endpoint = apiBase ? `${apiBase}/index_repo` : '/index_repo';
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: getAuthHeaders(),
            body: JSON.stringify({ repo_dir: repoDir })
        });

        const data = await response.json();

        if (data.ok) {
            showStatus('index-status', 
                `Successfully indexed! Found ${data.chunks} chunks. Repository ID: ${data.repo_id}`, 
                'success');
            fillRepoPath(repoDir);
        } else {
            showStatus('index-status', `Error: ${data.error}`, 'error');
        }
    } catch (error) {
        showStatus('index-status', `Network error: ${error.message}`, 'error');
    } finally {
        btn.disabled = false;
    }
});

// Setup auto-detect mode toggle
document.addEventListener('DOMContentLoaded', () => {
    const autoDetectCheckbox = document.getElementById('auto-detect-mode');
    const analysisTypeSelect = document.getElementById('analysis-type');
    
    if (autoDetectCheckbox && analysisTypeSelect) {
        // Toggle dropdown visibility based on checkbox
        autoDetectCheckbox.addEventListener('change', (e) => {
            const isAuto = e.target.checked;
            analysisTypeSelect.style.display = isAuto ? 'none' : 'block';
        });
        
        // Set initial state
        analysisTypeSelect.style.display = autoDetectCheckbox.checked ? 'none' : 'block';
    }
});

// Add language selection UI to generation (if we add a generate section)
// For now, chat will auto-detect language from existing code

// Chat / Ask question
// Hybrid code search — the retrieval core, no LLM involved.
document.getElementById('search-btn')?.addEventListener('click', async () => {
    const repoDir = document.getElementById('search-repo-dir').value.trim();
    const query = document.getElementById('search-query').value.trim();
    const t = (k, fallback) => {
        const v = (typeof i18n !== 'undefined') ? i18n.t(k) : k;
        return v === k ? fallback : v;
    };

    if (!repoDir || !query) {
        showStatus('search-status', t('searchNeedsBoth', 'Enter a repository path and a query'), 'error');
        return;
    }

    const btn = document.getElementById('search-btn');
    const resultsEl = document.getElementById('search-results');
    btn.disabled = true;
    resultsEl.innerHTML = '';
    showStatus('search-status', t('searching', 'Searching...'), 'loading');

    try {
        const apiBase = (typeof API_BASE !== 'undefined' && API_BASE) ? API_BASE : '';
        const response = await fetch(apiBase ? `${apiBase}/search` : '/search', {
            method: 'POST',
            headers: getAuthHeaders(),
            body: JSON.stringify({ repo_dir: repoDir, query: query, k: 8 })
        });
        const data = await response.json();

        if (!data.ok) {
            showStatus('search-status', `Error: ${data.error}`, 'error');
            return;
        }

        const results = data.results || [];
        if (results.length === 0) {
            showStatus('search-status', t('searchNoResults', 'No results — is this repository indexed?'), 'error');
            return;
        }

        hideStatus('search-status');
        resultsEl.innerHTML = results.map(r => {
            const sources = (r.match_sources || []).map(src =>
                `<span class="match-badge match-${src}">${src === 'semantic' ? t('matchSemantic', 'semantic') : t('matchKeyword', 'keyword')}</span>`
            ).join('');
            const location = `${escapeHtml(r.file)}:${r.start}-${r.end}`;
            return `<div class="search-result">
                <div class="search-result-header">
                    <code class="search-result-path">${location}</code>${sources}
                </div>
                <pre class="search-result-snippet"><code>${escapeHtml(r.snippet || '')}</code></pre>
            </div>`;
        }).join('');
    } catch (error) {
        showStatus('search-status', `Network error: ${error.message}`, 'error');
    } finally {
        btn.disabled = false;
    }
});

document.getElementById('search-query')?.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') document.getElementById('search-btn').click();
});

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

document.getElementById('chat-btn').addEventListener('click', async () => {
    const repoDir = document.getElementById('chat-repo-dir').value.trim();
    const question = document.getElementById('question').value.trim();
    const autoDetectCheckbox = document.getElementById('auto-detect-mode');
    const analysisTypeSelect = document.getElementById('analysis-type');
    
    // Determine analysis type: auto-detect if checkbox is checked, otherwise use manual selection
    const useAutoDetect = autoDetectCheckbox ? autoDetectCheckbox.checked : true;
    const selectedAnalysisType = useAutoDetect ? null : (analysisTypeSelect ? analysisTypeSelect.value : null);

    if (!repoDir || !question) {
        showStatus('chat-status', 'Please enter both repository path and question', 'error');
        return;
    }

    const btn = document.getElementById('chat-btn');
    btn.disabled = true;
    hideStatus('chat-status');
    showStatus('chat-status', 'Analyzing code and generating answer...', 'loading');
    
    // Show results section
    document.getElementById('results-section').style.display = 'block';
    document.getElementById('answer').textContent = 'Loading...';
    document.getElementById('citations').innerHTML = '';

    try {
        // Use relative path if API_BASE is empty (same origin), otherwise use full URL
        const apiBase = (typeof API_BASE !== 'undefined' && API_BASE) ? API_BASE : '';
        const endpoint = apiBase ? `${apiBase}/chat` : '/chat';
        
        // Build request body - only include analysis_type if manually selected
        const requestBody = {
            repo_dir: repoDir,
            question: question
        };
        
        // Only include analysis_type if manually selected
        if (!useAutoDetect && selectedAnalysisType) {
            requestBody.analysis_type = selectedAnalysisType;
        }
        // If autoDetect is true, backend will automatically detect the analysis type
        
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: getAuthHeaders(),
            body: JSON.stringify(requestBody)
        });

        const data = await response.json();

        if (data.ok) {
            // Display answer
            const answerEl = document.getElementById('answer');
            answerEl.textContent = data.answer;
            
            // Format answer (basic markdown support)
            answerEl.innerHTML = formatMarkdown(data.answer);

            // Display citations
            const citationsEl = document.getElementById('citations');
            if (data.citations && data.citations.length > 0) {
                citationsEl.innerHTML = data.citations.map(citation => `
                    <div class="citation-item">
                        <div class="file">${citation.file.split('\\').pop().split('/').pop()}</div>
                        <div class="lines">Lines ${citation.start}-${citation.end}</div>
                    </div>
                `).join('');
            } else {
                citationsEl.innerHTML = '<p>No citations available</p>';
            }

            hideStatus('chat-status');
            showStatus('chat-status', 'Answer generated successfully!', 'success');
        } else {
            document.getElementById('answer').textContent = `Error: ${data.error}`;
            hideStatus('chat-status');
            showStatus('chat-status', `Error: ${data.error}`, 'error');
        }
    } catch (error) {
        document.getElementById('answer').textContent = `Network error: ${error.message}`;
        hideStatus('chat-status');
        showStatus('chat-status', `Network error: ${error.message}`, 'error');
    } finally {
        btn.disabled = false;
    }
});

// Simple markdown formatting
function formatMarkdown(text) {
    // Code blocks
    text = text.replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>');
    // Inline code
    text = text.replace(/`([^`]+)`/g, '<code>$1</code>');
    // Bold
    text = text.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    // Headers
    text = text.replace(/^### (.+)$/gm, '<h3>$1</h3>');
    text = text.replace(/^## (.+)$/gm, '<h2>$1</h2>');
    text = text.replace(/^# (.+)$/gm, '<h1>$1</h1>');
    // Line breaks
    text = text.replace(/\n/g, '<br>');
    return text;
}

// Allow Enter key to submit (Ctrl+Enter for chat)
document.getElementById('question').addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && e.ctrlKey) {
        document.getElementById('chat-btn').click();
    }
});

