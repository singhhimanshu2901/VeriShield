import { useState } from "react";

import {
  Shield,
  Search,
  Activity,
  ArrowLeft,
  Link,
  User,
  CheckCircle,
  AlertTriangle,
  Database,
  Scan,
  Lock,
  Bell,
  LayoutDashboard,
  Settings,
  FileText,
  Clock,
  Users,
  TrendingUp,
  Menu,
  ChevronRight,
  ExternalLink,
  LoaderCircle,
  BarChart3,
  UserRound,
} from "lucide-react";

import "./styles.css";

/* =====================================================
   SOCIAL PLATFORMS
===================================================== */

const platforms = [
  {
    id: "instagram",
    name: "Instagram",
    logo: "◎",
    logoClass: "instagram-logo",
  },
  {
    id: "facebook",
    name: "Facebook",
    logo: "f",
    logoClass: "facebook-logo",
  },
  {
    id: "x",
    name: "X",
    logo: "𝕏",
    logoClass: "x-logo",
  },
  {
    id: "linkedin",
    name: "LinkedIn",
    logo: "in",
    logoClass: "linkedin-logo",
  },
];

/* =====================================================
   MAIN APP
===================================================== */

function App() {
  const [page, setPage] = useState("dashboard");

  const [selectedPlatform, setSelectedPlatform] = useState(null);

  const [searchType, setSearchType] = useState(null);

  const [value, setValue] = useState("");

  const [loading, setLoading] = useState(false);

  const [result, setResult] = useState(null);

  /* ---------------------------------------------------
     OPEN ANALYZER
  --------------------------------------------------- */

  const openAnalyzer = () => {
    setPage("analyze");
    setSelectedPlatform(null);
    setSearchType(null);
    setValue("");
    setResult(null);
  };

  /* ---------------------------------------------------
     ANALYZE PROFILE
  --------------------------------------------------- */

  const handleAnalyze = async () => {
    if (!selectedPlatform || !searchType || !value.trim()) {
      return;
    }

    setLoading(true);
    setResult(null);

    try {
      const response = await fetch(
        `${
          import.meta.env.VITE_API_BASE_URL ||
          "http://127.0.0.1:8000"
        }/api/analyze`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            platform: selectedPlatform,
            search_type: searchType,
            value: value.trim(),
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Analysis failed");
      }

      setResult(data);
    } catch (error) {
      setResult({
        error: error.message,
      });
    } finally {
      setLoading(false);
    }
  };

  /* ---------------------------------------------------
     RENDER
  --------------------------------------------------- */

  return (
    <div className="app">

      {/* =================================================
          SIDEBAR
      ================================================= */}

      <aside className="sidebar">

        <div className="brand">

          <div className="brand-icon">
            <Shield size={23} />
          </div>

          <div>
            <div className="brand-title">
              VERISHIELD
            </div>

            <div className="brand-subtitle">
              VERIFY BEFORE YOU TRUST
            </div>
          </div>

        </div>


        {/* COMMAND */}

        <div className="nav-section">

          <div className="nav-label">
            COMMAND
          </div>


          <button
            className={`nav-item ${
              page === "dashboard" ? "active" : ""
            }`}
            onClick={() => setPage("dashboard")}
          >
            <LayoutDashboard size={18} />
            Dashboard
          </button>


          <button
            className={`nav-item ${
              page === "analyze" ? "active" : ""
            }`}
            onClick={openAnalyzer}
          >
            <Search size={18} />
            Analyze Profile
          </button>


          <button className="nav-item">
            <BarChart3 size={18} />
            Analytics
          </button>


          <button className="nav-item">
            <FileText size={18} />
            Reports
          </button>

        </div>


        {/* SYSTEM */}

        <div className="nav-section">

          <div className="nav-label">
            SYSTEM
          </div>


          <button className="nav-item">
            <Activity size={18} />
            System Status
          </button>


          <button className="nav-item">
            <Settings size={18} />
            Settings
          </button>

        </div>


        {/* SIDEBAR STATUS */}

        <div className="sidebar-bottom">

          <div className="system-status">

            <span className="status-dot"></span>

            <div>

              <div className="status-title">
                SYSTEM ONLINE
              </div>

              <div className="status-text">
                All systems operational
              </div>

            </div>

          </div>

        </div>

      </aside>


      {/* =================================================
          MAIN
      ================================================= */}

      <main className="main">


        {/* TOPBAR */}

        <header className="topbar">

          <div className="topbar-left">

            <span className="breadcrumb">
              VERISHIELD
            </span>

            <span className="slash">
              /
            </span>

            <span className="breadcrumb-current">
              {page === "dashboard"
                ? "DASHBOARD"
                : "PROFILE ANALYSIS"}
            </span>

          </div>


          <div className="topbar-right">

            <div className="system-time">
              LIVE MONITORING
            </div>


            <button className="icon-button">

              <Bell size={19} />

              <span className="notification-dot"></span>

            </button>


            <div className="avatar">
              HS
            </div>

          </div>

        </header>


        {/* CONTENT */}

        <div className="content">

          {page === "dashboard" && (
            <Dashboard
              onAnalyze={openAnalyzer}
            />
          )}


          {page === "analyze" && (
            <AnalyzePage
              selectedPlatform={selectedPlatform}
              setSelectedPlatform={setSelectedPlatform}
              searchType={searchType}
              setSearchType={setSearchType}
              value={value}
              setValue={setValue}
              loading={loading}
              result={result}
              handleAnalyze={handleAnalyze}
              onBack={() => {
                setPage("dashboard");
                setSelectedPlatform(null);
                setSearchType(null);
                setResult(null);
              }}
            />
          )}

        </div>

      </main>

    </div>
  );
}


/* =====================================================
   DASHBOARD
===================================================== */

function Dashboard({ onAnalyze }) {

  return (
    <div className="dashboard">


      {/* PAGE HEADING */}

      <div className="page-heading">

        <div>

          <div className="eyebrow">
            THREAT INTELLIGENCE PLATFORM
          </div>

          <h1>
            Security Operations
          </h1>

          <p>
            Monitor and investigate suspicious
            social media profiles.
          </p>

        </div>


        <button
          className="primary-button"
          onClick={onAnalyze}
        >
          <Search size={18} />
          Analyze Profile
        </button>

      </div>


      {/* =================================================
          STAT CARDS
      ================================================= */}

      <div className="stats-grid">

        <StatCard
          label="PROFILES ANALYZED"
          value="1,284"
          change="+12.8%"
          icon={<Search size={20} />}
        />


        <StatCard
          label="THREATS DETECTED"
          value="187"
          change="+8.4%"
          icon={<Shield size={20} />}
        />


        <StatCard
          label="HIGH RISK"
          value="43"
          change="+4.1%"
          icon={<Activity size={20} />}
        />


        <StatCard
          label="SYSTEM ACCURACY"
          value="94.7%"
          change="+1.2%"
          icon={<BarChart3 size={20} />}
        />

      </div>


      {/* =================================================
          MAIN PANELS
      ================================================= */}

      <div className="panel-grid">


        {/* THREAT ACTIVITY */}

        <div className="panel large-panel">

          <div className="panel-header">

            <div>

              <div className="panel-title">
                Threat Activity
              </div>

              <div className="panel-subtitle">
                Profile risk detection over time
              </div>

            </div>


            <div className="live-badge">

              <span></span>
              LIVE

            </div>

          </div>


          <div className="fake-chart">

            <div className="chart-line line-one"></div>

            <div className="chart-line line-two"></div>

            <div className="chart-line line-three"></div>

            <div className="chart-grid"></div>


            <div className="chart-labels">

              <span>MON</span>
              <span>TUE</span>
              <span>WED</span>
              <span>THU</span>
              <span>FRI</span>
              <span>SAT</span>
              <span>SUN</span>

            </div>

          </div>

        </div>


        {/* RISK DISTRIBUTION */}

        <div className="panel">

          <div className="panel-header">

            <div>

              <div className="panel-title">
                Risk Distribution
              </div>

              <div className="panel-subtitle">
                Current profile classification
              </div>

            </div>

          </div>


          <div className="risk-chart">

            <div className="donut">

              <div className="donut-inner">

                <strong>
                  1,284
                </strong>

                <span>
                  PROFILES
                </span>

              </div>

            </div>


            <div className="risk-list">

              <RiskItem
                label="Clean"
                value="72%"
              />

              <RiskItem
                label="Low Risk"
                value="14%"
              />

              <RiskItem
                label="Medium Risk"
                value="9%"
              />

              <RiskItem
                label="High Risk"
                value="5%"
              />

            </div>

          </div>

        </div>

      </div>


      {/* =================================================
          RECENT INVESTIGATIONS
      ================================================= */}

      <div className="panel">

        <div className="panel-header">

          <div>

            <div className="panel-title">
              Recent Investigations
            </div>

            <div className="panel-subtitle">
              Latest profile analysis activity
            </div>

          </div>


          <button className="text-button">

            View All
            <ChevronRight size={16} />

          </button>

        </div>


        <div className="table">

          <div className="table-head">

            <span>PROFILE</span>
            <span>PLATFORM</span>
            <span>RISK SCORE</span>
            <span>STATUS</span>
            <span>TIME</span>

          </div>


          <Investigation
            username="@example_user"
            platform="Instagram"
            score="82%"
            status="HIGH RISK"
            time="2 min ago"
          />


          <Investigation
            username="@sample_account"
            platform="X"
            score="61%"
            status="MEDIUM"
            time="8 min ago"
          />


          <Investigation
            username="@john_doe"
            platform="Facebook"
            score="23%"
            status="CLEAN"
            time="14 min ago"
          />

        </div>

      </div>

    </div>
  );
}


/* =====================================================
   ANALYZE PAGE
===================================================== */

function AnalyzePage({
  selectedPlatform,
  setSelectedPlatform,
  searchType,
  setSearchType,
  value,
  setValue,
  loading,
  result,
  handleAnalyze,
  onBack,
}) {

  return (
    <div className="analyze-page">


      {/* PAGE HEADING */}

      <div className="page-heading">

        <div>

          <div className="eyebrow">
            PROFILE INVESTIGATION
          </div>

          <h1>
            Analyze a Profile
          </h1>

          <p>
            Select a social platform and provide
            the profile you want to investigate.
          </p>

        </div>

      </div>


      <div className="analyzer-layout">


        {/* =================================================
            LEFT ANALYZER CARD
        ================================================= */}

        <div className="analyzer-card">


          {/* STEP 1 */}

          {!selectedPlatform && (

            <>

              <div className="step-label">
                STEP 01
              </div>


              <h2>
                Select Social Platform
              </h2>


              <p className="card-description">
                Choose the platform where the
                account you want to investigate
                is located.
              </p>


              <div className="platform-grid">

                {platforms.map((platform) => (

                  <button
                    key={platform.id}
                    className="platform-card"
                    onClick={() =>
                      setSelectedPlatform(
                        platform.id
                      )
                    }
                  >

                    <div className="platform-icon">

                      <div
                        className={`social-logo ${platform.logoClass}`}
                      >
                        {platform.logo}
                      </div>

                    </div>


                    <span>
                      {platform.name}
                    </span>


                    <ChevronRight size={17} />

                  </button>

                ))}

              </div>

            </>

          )}


          {/* STEP 2 */}

          {selectedPlatform && !searchType && (

            <>

              <button
                className="back-button"
                onClick={() =>
                  setSelectedPlatform(null)
                }
              >

                <ArrowLeft size={17} />

                Back

              </button>


              <div className="step-label">
                STEP 02
              </div>


              <h2>
                Choose Search Method
              </h2>


              <p className="card-description">
                How would you like to locate the
                profile?
              </p>


              <div className="method-list">


                {/* PROFILE LINK */}

                <button
                  className="method-card"
                  onClick={() =>
                    setSearchType(
                      "profile_link"
                    )
                  }
                >

                  <div className="method-icon">
                    <Link size={22} />
                  </div>


                  <div>

                    <strong>
                      Search with Profile Link
                    </strong>

                    <span>
                      Use the complete profile URL
                    </span>

                  </div>


                  <ChevronRight size={18} />

                </button>


                {/* USERNAME */}

                <button
                  className="method-card"
                  onClick={() =>
                    setSearchType(
                      "username"
                    )
                  }
                >

                  <div className="method-icon">
                    <UserRound size={22} />
                  </div>


                  <div>

                    <strong>
                      Search with Username
                    </strong>

                    <span>
                      Search using the account username
                    </span>

                  </div>


                  <ChevronRight size={18} />

                </button>

              </div>

            </>

          )}


          {/* STEP 3 */}

          {selectedPlatform && searchType && (

            <>

              <button
                className="back-button"
                onClick={() =>
                  setSearchType(null)
                }
              >

                <ArrowLeft size={17} />

                Back

              </button>


              <div className="step-label">
                STEP 03
              </div>


              <h2>

                {searchType === "username"
                  ? "Enter Username"
                  : "Enter Profile Link"}

              </h2>


              <p className="card-description">

                {searchType === "username"
                  ? "Enter the username of the account you want to investigate."
                  : "Paste the complete profile URL."}

              </p>


              <div className="input-wrapper">

                <label>

                  {searchType === "username"
                    ? "USERNAME"
                    : "PROFILE URL"}

                </label>


                <div className="input-container">

                  {searchType === "username" ? (
                    <UserRound size={18} />
                  ) : (
                    <Link size={18} />
                  )}


                  <input
                    value={value}
                    onChange={(e) =>
                      setValue(e.target.value)
                    }
                    placeholder={
                      searchType === "username"
                        ? "@username"
                        : "https://..."
                    }
                  />

                </div>

              </div>


              <button
                className="primary-button analyze-button"
                onClick={handleAnalyze}
                disabled={
                  loading ||
                  !value.trim()
                }
              >

                {loading ? (

                  <>

                    <span className="spinner"></span>

                    Running Analysis...

                  </>

                ) : (

                  <>

                    <Shield size={18} />

                    Start Investigation

                  </>

                )}

              </button>

            </>

          )}

        </div>


        {/* =================================================
            RIGHT ANALYSIS PREVIEW
        ================================================= */}

        <div className="analysis-preview">


          {/* EMPTY */}

          {!result && !loading && (

            <div className="preview-empty">

              <div className="preview-icon">
                <Shield size={42} />
              </div>


              <h3>
                Ready to Analyze
              </h3>


              <p>
                Select a platform and search
                method to begin a forensic
                profile investigation.
              </p>


              <div className="pipeline">

                <span>
                  TIER-1 ML
                </span>

                <i>→</i>

                <span>
                  TIER-2 AI
                </span>

                <i>→</i>

                <span>
                  FORENSIC DOSSIER
                </span>

              </div>

            </div>

          )}


          {/* LOADING */}

          {loading && (

            <div className="preview-empty">

              <div className="loading-ring">

                <Shield size={38} />

              </div>


              <h3>
                Investigation Running
              </h3>


              <p>
                Collecting public profile
                artifacts and evaluating
                risk indicators...
              </p>

            </div>

          )}


          {/* RESULT */}

          {result && !result.error && (
            <ResultCard result={result} />
          )}


          {/* ERROR */}

          {result?.error && (

            <div className="error-card">

              <AlertTriangle size={30} />


              <h3>
                Analysis Failed
              </h3>


              <p>
                {result.error}
              </p>

            </div>

          )}

        </div>

      </div>

    </div>
  );
}


/* =====================================================
   RESULT CARD
===================================================== */

function ResultCard({ result }) {

  const score =
    Number(result.tier1_score || 0) * 100;


  const clean =
    result.threat_type === "clean";


  return (

    <div className="result-card">


      <div className="result-header">

        <div>

          <div className="eyebrow">
            FORENSIC DOSSIER
          </div>

          <h2>
            Analysis Complete
          </h2>

        </div>


        <div
          className={`result-status ${
            clean ? "clean" : "danger"
          }`}
        >

          {clean
            ? "CLEAN"
            : "THREAT DETECTED"}

        </div>

      </div>


      <div className="score-section">

        <div
          className="score-circle"
          style={{
            "--score": `${Math.min(
              score,
              100
            )}%`,
          }}
        >

          <div>

            <strong>
              {score.toFixed(1)}%
            </strong>

            <span>
              FAKE PROBABILITY
            </span>

          </div>

        </div>

      </div>


      <div className="result-grid">

        <ResultMetric
          label="PLATFORM"
          value={
            result.platform ||
            "Unknown"
          }
        />


        <ResultMetric
          label="TIER-1 SCORE"
          value={`${score.toFixed(2)}%`}
        />


        <ResultMetric
          label="TIER-2 ESCALATED"
          value={
            result.escalated
              ? "YES"
              : "NO"
          }
        />


        <ResultMetric
          label="THREAT TYPE"
          value={
            result.threat_type ||
            "Unknown"
          }
        />

      </div>


      <div className="recommendation">

        <span>
          RECOMMENDED ACTION
        </span>


        <strong>
          {result.recommended_action ||
            "No action"}
        </strong>

      </div>

    </div>
  );
}


/* =====================================================
   STAT CARD
===================================================== */

function StatCard({
  label,
  value,
  change,
  icon,
}) {

  return (

    <div className="stat-card">

      <div className="stat-icon">
        {icon}
      </div>


      <div className="stat-label">
        {label}
      </div>


      <div className="stat-value">
        {value}
      </div>


      <div className="stat-change">
        {change} this week
      </div>

    </div>
  );
}


/* =====================================================
   RISK ITEM
===================================================== */

function RiskItem({
  label,
  value,
}) {

  return (

    <div className="risk-item">

      <div className="risk-name">

        <span className="risk-dot"></span>

        {label}

      </div>


      <strong>
        {value}
      </strong>

    </div>
  );
}


/* =====================================================
   INVESTIGATION
===================================================== */

function Investigation({
  username,
  platform,
  score,
  status,
  time,
}) {

  return (

    <div className="table-row">

      <span className="profile-name">
        {username}
      </span>


      <span>
        {platform}
      </span>


      <span className="score">
        {score}
      </span>


      <span
        className={`status ${
          status === "CLEAN"
            ? "status-clean"
            : status === "MEDIUM"
            ? "status-medium"
            : "status-danger"
        }`}
      >
        {status}
      </span>


      <span className="time">
        {time}
      </span>

    </div>
  );
}


/* =====================================================
   RESULT METRIC
===================================================== */

function ResultMetric({
  label,
  value,
}) {

  return (

    <div className="result-metric">

      <span>
        {label}
      </span>


      <strong>
        {value}
      </strong>

    </div>
  );
}


/* =====================================================
   EXPORT
===================================================== */

export default App;