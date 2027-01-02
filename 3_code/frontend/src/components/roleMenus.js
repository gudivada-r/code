import {
    LayoutDashboard, MessageSquare, Calendar, BookOpen, TrendingUp, Clock, Users, FileText, Heart,
    GraduationCap, Shield, History, Brain, ScanLine, Mic, ShieldAlert, Briefcase, Map, CreditCard,
    Database, Calculator, Target, Sun
} from 'lucide-react';

export const ROLE_LABELS = { admin: 'Administrator', dean: 'Dean', advisor: 'Advisor', faculty: 'Faculty', student: 'Student' };

/** The views this person may use, most senior first. The first one is where they land. */
export const allowedViews = (user) => {
    if (user?.is_admin) return ['admin', 'dean', 'advisor', 'faculty', 'student'];
    const views = [];
    if (user?.is_dean || user?.is_exec) views.push('dean');
    if (user?.is_advisor) views.push('advisor');
    if (user?.is_faculty) views.push('faculty');
    return views.length ? views : ['student'];
};

// Pages that belong to one role. Every other page is open to anyone signed in.
const ROLE_PAGES = {
    dean: 'dean', funding: 'dean', advisor: 'advisor', faculty: 'faculty',
    adminPanel: 'admin', adminEdnex: 'admin', adminAgentConfig: 'admin', integration: 'admin',
    quoteGen: 'admin', 'market-intel': 'admin',
};
export const canOpen = (tab, views) => !ROLE_PAGES[tab] || views.includes(ROLE_PAGES[tab]);

const ASK = { tab: 'chat', label: 'Ask Aura', icon: MessageSquare };
const CHATS = { tab: 'history', label: 'Past chats', icon: History };

/**
 * `main` is always visible; `more` sits behind "More tools".
 * `show` names switches from the admin's Navigation Modules settings; all must be on.
 */
const MENUS = {
    student: {
        main: [
            { tab: 'dashboard', label: 'Home', icon: LayoutDashboard },
            ASK,
            { tab: 'courses', label: 'Courses', icon: BookOpen, show: ['showAcademics'] },
            { tab: 'schedule', label: 'Schedule', icon: Calendar, show: ['showAcademics'] },
            { tab: 'degree-roadmap', label: 'Degree Roadmap', icon: Map, show: ['showAcademics'] },
            { tab: 'holds', label: 'Holds & Alerts', icon: ShieldAlert, show: ['showTools'] },
            { tab: 'tutoring', label: 'Tutoring', icon: GraduationCap, show: ['showTools', 'showTutoring'] },
            { tab: 'financial', label: 'Financial Aid', icon: CreditCard, show: ['showTools'] },
        ],
        more: [
            { tab: 'syllabus', label: 'Syllabus Scanner', icon: ScanLine, show: ['showDailyTools'] },
            { tab: 'voice-notes', label: 'Lecture Notes', icon: Mic, show: ['showDailyTools'] },
            { tab: 'forms', label: 'Drop/Add Forms', icon: FileText, show: ['showDailyTools'] },
            { tab: 'calendar', label: 'Student Life Calendar', icon: Calendar, show: ['showAcademics'] },
            { tab: 'progress', label: 'Progress', icon: TrendingUp, show: ['showRecords'] },
            { ...CHATS, show: ['showRecords'] },
            { tab: 'timer', label: 'Study Timer', icon: Clock, show: ['showTools'] },
            { tab: 'smart-study', label: 'Flashcards', icon: Brain, show: ['showTools'] },
            { tab: 'career', label: 'Career Pathfinder', icon: Briefcase, show: ['showTools', 'showCareer'] },
            { tab: 'social', label: 'Social Campus', icon: Users, show: ['showCampusLife', 'showSocial'] },
            { tab: 'wellness', label: 'Wellness', icon: Heart, show: ['showCampusLife', 'showWellness'] },
        ],
    },
    faculty: { main: [{ tab: 'dashboard', label: 'My Students', icon: Users }, ASK, CHATS] },
    advisor: { main: [{ tab: 'dashboard', label: 'My Students', icon: Users }, ASK, CHATS] },
    dean: {
        main: [
            { tab: 'dashboard', label: 'Today', icon: Sun },
            ASK,
            { tab: 'funding', label: 'Funding Radar', icon: Target },
            { tab: 'dean', label: 'College Numbers', icon: TrendingUp },
            CHATS,
        ],
    },
    admin: {
        main: [
            { tab: 'dashboard', label: 'Admin Panel', icon: Shield },
            ASK,
            { tab: 'integration', label: 'Data Integration', icon: Map },
            { tab: 'adminEdnex', label: 'EdNex Setup', icon: Database },
            { tab: 'adminAgentConfig', label: 'AI Settings', icon: Brain },
            { tab: 'quoteGen', label: 'Quote Generator', icon: Calculator },
            { tab: 'market-intel', label: 'Market Intelligence', icon: Target },
            // Kept behind the same switch as before, so they stay hidden during app review
            { tab: 'ednex', label: 'Project EdNex', icon: Briefcase, adminSwitch: true },
            { tab: 'license', label: 'Access & Subscription', icon: Shield, adminSwitch: true },
        ],
    },
};

export const menuFor = (role, navConfig = {}) => {
    const adminSwitch = window.location.search.includes('admin=true') || localStorage.getItem('aura_admin') === 'true';
    const visible = (item) =>
        (item.show || []).every((key) => navConfig[key] !== false) && (!item.adminSwitch || adminSwitch);
    const { main, more = [] } = MENUS[role] || MENUS.student;
    return { main: main.filter(visible), more: more.filter(visible) };
};

/** What the chat says and suggests to staff. Students keep the chat's own text. */
export const STAFF_CHAT = {
    dean: {
        title: 'Ask about your college',
        sub: 'I answer only from the data your college has in Aura. If Aura does not have it, I will say so.',
        suggestions: [
            { label: 'What should I look at first?', query: 'What should I look at first today, and why?' },
            { label: 'Which programs need help?', query: 'Which programs have the most students below a 2.5 GPA?' },
            { label: 'Who is close to finishing?', query: 'How many students are close to an outcome Texas pays for, and what is in their way?' },
            { label: 'What data is missing?', query: 'What data about my college does Aura not have yet?' },
        ],
    },
    advisor: {
        title: 'How can I help?',
        sub: 'Ask for help planning a meeting or writing to a student.',
        suggestions: [
            { label: 'Plan a meeting', query: 'Help me plan a 20-minute meeting with a student whose grades are falling.' },
            { label: 'Write a check-in email', query: 'Write a short, kind check-in email to a student who has missed class.' },
        ],
    },
    faculty: {
        title: 'How can I help?',
        sub: 'Ask for help supporting a student or planning a class.',
        suggestions: [
            { label: 'Write a check-in email', query: 'Write a short, kind check-in email to a student who has missed class.' },
            { label: 'Help a struggling student', query: 'What can I do for a student who is failing quizzes but attends class?' },
        ],
    },
};
STAFF_CHAT.admin = STAFF_CHAT.dean;
