import { PrismaClient } from "@prisma/client";
import bcrypt from "bcryptjs";
import { seedScopus } from "./seed-scopus";

const db = new PrismaClient();
const PASSWORD = "Password123!";

async function hash(pw: string) {
  return bcrypt.hash(pw, 10);
}

async function seedOrganisation() {
  const institution = await db.institution.create({
    data: { name: "Meridian International University", country: "Malaysia" },
  });

  const facultyDefs = [
    { name: "Faculty of Business & Management", departments: ["Department of Management", "Department of Entrepreneurship"] },
    { name: "Faculty of Computing & Informatics", departments: ["Department of Information Systems", "Department of Computer Science"] },
    { name: "Faculty of Engineering", departments: ["Department of Industrial Engineering"] },
    { name: "Faculty of Education & Social Sciences", departments: ["Department of Education Studies"] },
  ];

  const faculties: Record<string, { id: string; departments: Record<string, string> }> = {};
  for (const f of facultyDefs) {
    const faculty = await db.faculty.create({ data: { name: f.name, institutionId: institution.id } });
    const departments: Record<string, string> = {};
    for (const d of f.departments) {
      const dept = await db.department.create({ data: { name: d, facultyId: faculty.id } });
      departments[d] = dept.id;
    }
    faculties[f.name] = { id: faculty.id, departments };
  }

  const centre1 = await db.researchCentre.create({
    data: { name: "Centre for AI & Digital Innovation", departmentId: faculties["Faculty of Computing & Informatics"].departments["Department of Information Systems"] },
  });
  const centre2 = await db.researchCentre.create({
    data: { name: "Centre for Sustainability Research", departmentId: faculties["Faculty of Business & Management"].departments["Department of Management"] },
  });

  return { institution, faculties, centres: { centre1, centre2 } };
}

interface DemoUserDef {
  email: string;
  role: string;
  fullName: string;
  academicTitle?: string;
  position: string;
  facultyName?: string;
  departmentName?: string;
  centreId?: string;
  researchInterests: string;
  expertiseAreas: string;
  keywords: string;
  orcid?: string;
  scopusAuthorId?: string;
}

async function seedUsers(org: Awaited<ReturnType<typeof seedOrganisation>>) {
  const passwordHash = await hash(PASSWORD);

  const defs: DemoUserDef[] = [
    {
      email: "admin@mjnavigator.edu",
      role: "SYSTEM_ADMIN",
      fullName: "Ahmad Zulkifli",
      position: "Research Assistant",
      researchInterests: "research systems, data governance",
      expertiseAreas: "systems administration",
      keywords: "admin, governance",
    },
    {
      email: "vc.research@mjnavigator.edu",
      role: "UNIVERSITY_ADMIN",
      academicTitle: "Prof. Dr",
      fullName: "Prof. Dr Chandran Pillai",
      position: "Professor",
      facultyName: "Faculty of Business & Management",
      researchInterests: "research policy, university rankings",
      expertiseAreas: "research management",
      keywords: "research policy, higher education",
    },
    {
      email: "dean.computing@mjnavigator.edu",
      role: "FACULTY_ADMIN",
      academicTitle: "Assoc. Prof. Dr",
      fullName: "Assoc. Prof. Dr Farah Idris",
      position: "Associate Professor",
      facultyName: "Faculty of Computing & Informatics",
      researchInterests: "research administration, digital transformation",
      expertiseAreas: "faculty research management",
      keywords: "digital transformation, computing",
    },
    {
      email: "prof.aisha@mjnavigator.edu",
      role: "SUPERVISOR",
      academicTitle: "Prof. Dr",
      fullName: "Prof. Dr Aisha Rahman",
      position: "Professor",
      facultyName: "Faculty of Business & Management",
      departmentName: "Department of Entrepreneurship",
      centreId: org.centres.centre2.id,
      researchInterests: "entrepreneurship, SME digitalisation, sustainability",
      expertiseAreas: "PLS-SEM, mixed methods, technology adoption",
      keywords: "SME, entrepreneurship, sustainability, digitalisation",
      orcid: "0000-0002-1234-5678",
      scopusAuthorId: "57200012345",
    },
    {
      email: "dr.tan@mjnavigator.edu",
      role: "RESEARCHER",
      academicTitle: "Dr",
      fullName: "Dr Tan Wei Ming",
      position: "Senior Lecturer",
      facultyName: "Faculty of Computing & Informatics",
      departmentName: "Department of Information Systems",
      centreId: org.centres.centre1.id,
      researchInterests: "artificial intelligence, technology adoption, information systems",
      expertiseAreas: "machine learning, survey research, SEM",
      keywords: "artificial intelligence, AI adoption, information systems",
      orcid: "0000-0002-9876-5432",
      scopusAuthorId: "57200054321",
    },
    {
      email: "dr.lee@mjnavigator.edu",
      role: "RESEARCHER",
      academicTitle: "Dr",
      fullName: "Dr Lee Hui Xin",
      position: "Associate Professor",
      facultyName: "Faculty of Education & Social Sciences",
      departmentName: "Department of Education Studies",
      researchInterests: "digital learning, educational technology, student engagement",
      expertiseAreas: "qualitative research, thematic analysis",
      keywords: "e-learning, education technology, student engagement",
      orcid: "0000-0003-1111-2222",
    },
    {
      email: "dr.kumar@mjnavigator.edu",
      role: "RESEARCHER",
      academicTitle: "Dr",
      fullName: "Dr Kumar Selvam",
      position: "Senior Lecturer",
      facultyName: "Faculty of Engineering",
      departmentName: "Department of Industrial Engineering",
      researchInterests: "sustainable manufacturing, green supply chain",
      expertiseAreas: "life cycle assessment, operations research",
      keywords: "sustainability, supply chain, manufacturing",
    },
    {
      email: "siti.phd@mjnavigator.edu",
      role: "STUDENT",
      fullName: "Siti Nur Aina",
      position: "PhD Student",
      facultyName: "Faculty of Business & Management",
      departmentName: "Department of Entrepreneurship",
      researchInterests: "SME digitalisation, technology adoption",
      expertiseAreas: "quantitative survey research",
      keywords: "SME, digitalisation, adoption",
    },
    {
      email: "farid.master@mjnavigator.edu",
      role: "STUDENT",
      fullName: "Farid Hakimi",
      position: "Master Student",
      facultyName: "Faculty of Computing & Informatics",
      departmentName: "Department of Information Systems",
      researchInterests: "generative AI, chatbot adoption",
      expertiseAreas: "survey research",
      keywords: "generative AI, chatbot, adoption",
    },
  ];

  const users: Record<string, { id: string; email: string }> = {};

  for (const d of defs) {
    const facultyId = d.facultyName ? org.faculties[d.facultyName]?.id : undefined;
    const departmentId = d.facultyName && d.departmentName ? org.faculties[d.facultyName]?.departments[d.departmentName] : undefined;

    const user = await db.user.create({
      data: {
        email: d.email,
        passwordHash,
        role: d.role,
        institutionId: org.institution.id,
        facultyId,
        departmentId,
        centreId: d.centreId,
        lastLoginAt: new Date(Date.now() - Math.random() * 5 * 24 * 60 * 60 * 1000),
        profile: {
          create: {
            fullName: d.fullName,
            academicTitle: d.academicTitle,
            position: d.position,
            researchInterests: d.researchInterests,
            expertiseAreas: d.expertiseAreas,
            keywords: d.keywords,
            orcid: d.orcid,
            scopusAuthorId: d.scopusAuthorId,
            bio: `${d.fullName} is a ${d.position.toLowerCase()} researching ${d.researchInterests}.`,
          },
        },
      },
    });
    users[d.email] = { id: user.id, email: user.email };
  }

  return users;
}

const THEORIES = [
  { name: "Technology Acceptance Model (TAM)", author: "Davis", year: 1989, field: "Information Systems", constructs: "Perceived usefulness, perceived ease of use, behavioural intention", explanation: "Explains user acceptance of technology through perceived usefulness and ease of use.", applications: "IS adoption, e-commerce, mobile apps", strengths: "Parsimonious, widely validated", limitations: "Limited explanatory power for social/organisational factors", contexts: "Individual technology adoption studies" },
  { name: "Unified Theory of Acceptance and Use of Technology (UTAUT)", author: "Venkatesh et al.", year: 2003, field: "Information Systems", constructs: "Performance expectancy, effort expectancy, social influence, facilitating conditions", explanation: "Integrates eight prior technology acceptance models into one unified framework.", applications: "Organisational IT adoption", strengths: "High explanatory power (~70% variance)", limitations: "Complex, many moderators", contexts: "Workplace technology adoption" },
  { name: "Theory of Planned Behaviour (TPB)", author: "Ajzen", year: 1991, field: "Psychology", constructs: "Attitude, subjective norm, perceived behavioural control, intention", explanation: "Predicts deliberate behaviour through attitudes, norms and perceived control.", applications: "Health behaviour, entrepreneurship intention", strengths: "Broad applicability across behaviours", limitations: "Assumes rational decision-making", contexts: "Intention-behaviour studies" },
  { name: "Resource-Based View (RBV)", author: "Barney", year: 1991, field: "Strategy", constructs: "Valuable, rare, inimitable, non-substitutable resources", explanation: "Firm performance stems from valuable, rare, inimitable and non-substitutable resources.", applications: "Competitive advantage, firm performance", strengths: "Explains sustained competitive advantage", limitations: "Static, under-specifies resource development", contexts: "Strategic management research" },
  { name: "Dynamic Capabilities Theory", author: "Teece, Pisano & Shuen", year: 1997, field: "Strategy", constructs: "Sensing, seizing, reconfiguring capabilities", explanation: "Extends RBV to explain how firms adapt resources in changing environments.", applications: "Innovation, digital transformation", strengths: "Explains adaptation in dynamic markets", limitations: "Difficult to operationalise/measure", contexts: "Fast-changing industry contexts" },
  { name: "Diffusion of Innovation Theory", author: "Rogers", year: 1962, field: "Innovation", constructs: "Relative advantage, compatibility, complexity, trialability, observability", explanation: "Explains how innovations spread through a population over time.", applications: "Technology adoption, policy diffusion", strengths: "Rich, widely applicable framework", limitations: "Pro-innovation bias", contexts: "New product/technology adoption" },
  { name: "Institutional Theory", author: "DiMaggio & Powell", year: 1983, field: "Management", constructs: "Coercive, mimetic, normative isomorphism", explanation: "Organisations conform to institutional pressures to gain legitimacy.", applications: "Organisational change, CSR adoption", strengths: "Explains organisational conformity", limitations: "Under-explains variation between firms", contexts: "Institutional/regulatory environments" },
  { name: "Social Exchange Theory", author: "Blau", year: 1964, field: "Psychology", constructs: "Reciprocity, trust, commitment", explanation: "Social behaviour is the result of an exchange process weighing costs and benefits.", applications: "Employee engagement, knowledge sharing", strengths: "Explains relational dynamics", limitations: "Assumes rational cost-benefit analysis", contexts: "Workplace relationship studies" },
  { name: "Stakeholder Theory", author: "Freeman", year: 1984, field: "Management", constructs: "Stakeholder salience, legitimacy, power, urgency", explanation: "Firms should manage for the benefit of all stakeholders, not just shareholders.", applications: "CSR, sustainability, governance", strengths: "Broadens firm responsibility", limitations: "Prioritisation among stakeholders unclear", contexts: "CSR and sustainability research" },
  { name: "Agency Theory", author: "Jensen & Meckling", year: 1976, field: "Strategy", constructs: "Principal-agent relationship, information asymmetry", explanation: "Examines conflicts of interest between principals and agents.", applications: "Corporate governance, executive compensation", strengths: "Explains governance mechanisms", limitations: "Assumes opportunistic behaviour", contexts: "Governance and ownership studies" },
  { name: "Contingency Theory", author: "Fiedler", year: 1964, field: "Leadership", constructs: "Situational favourableness, leadership style fit", explanation: "Effectiveness depends on fit between leadership style and situation.", applications: "Leadership effectiveness studies", strengths: "Context-sensitive", limitations: "Style measurement criticised", contexts: "Leadership and organisational studies" },
  { name: "Transformational Leadership Theory", author: "Bass", year: 1985, field: "Leadership", constructs: "Idealised influence, inspirational motivation, intellectual stimulation, individualised consideration", explanation: "Leaders motivate followers to exceed expectations through vision and inspiration.", applications: "Employee performance, innovation", strengths: "Strong link to performance outcomes", limitations: "Overlaps with charismatic leadership", contexts: "Leadership and HR research" },
  { name: "Self-Determination Theory", author: "Deci & Ryan", year: 1985, field: "Psychology", constructs: "Autonomy, competence, relatedness", explanation: "Motivation is driven by satisfying innate psychological needs.", applications: "Employee motivation, education", strengths: "Explains intrinsic motivation", limitations: "Cultural universality debated", contexts: "Motivation research" },
  { name: "Job Demands-Resources Theory", author: "Bakker & Demerouti", year: 2007, field: "Human Resource Management", constructs: "Job demands, job resources, burnout, engagement", explanation: "Balance between job demands and resources predicts wellbeing and performance.", applications: "Employee wellbeing, burnout studies", strengths: "Flexible across occupations", limitations: "Resource/demand classification can be ambiguous", contexts: "Occupational health research" },
  { name: "Upper Echelons Theory", author: "Hambrick & Mason", year: 1984, field: "Strategy", constructs: "Executive characteristics, strategic choices", explanation: "Organisational outcomes reflect the characteristics of top executives.", applications: "Corporate strategy, governance", strengths: "Links demographics to firm outcomes", limitations: "Demographic proxies criticised", contexts: "Top management team research" },
  { name: "Signaling Theory", author: "Spence", year: 1973, field: "Strategy", constructs: "Information asymmetry, signals, signal cost", explanation: "Parties with more information send signals to those with less to reduce asymmetry.", applications: "IPO underpricing, HR recruitment", strengths: "Explains information asymmetry resolution", limitations: "Signal interpretation can vary by receiver", contexts: "Finance, entrepreneurship, HR studies" },
  { name: "Social Network Theory", author: "Granovetter", year: 1973, field: "Management", constructs: "Ties, embeddedness, structural holes", explanation: "Explains outcomes through the structure and strength of social ties.", applications: "Knowledge transfer, collaboration research", strengths: "Rich structural analysis", limitations: "Data collection is resource-intensive", contexts: "Collaboration network studies" },
  { name: "Absorptive Capacity Theory", author: "Cohen & Levinthal", year: 1990, field: "Innovation", constructs: "Recognise, assimilate, transform, exploit knowledge", explanation: "A firm's ability to identify, assimilate and apply external knowledge drives innovation.", applications: "Innovation management, R&D", strengths: "Links learning to innovation outcomes", limitations: "Difficult to measure directly", contexts: "Innovation and knowledge management" },
  { name: "Triple Bottom Line", author: "Elkington", year: 1994, field: "Sustainability", constructs: "People, planet, profit", explanation: "Organisational performance should be measured across social, environmental and economic dimensions.", applications: "Sustainability reporting, CSR", strengths: "Holistic performance view", limitations: "Difficult to weigh dimensions consistently", contexts: "Sustainability and ESG research" },
  { name: "Technology-Organisation-Environment (TOE) Framework", author: "Tornatzky & Fleischer", year: 1990, field: "Information Systems", constructs: "Technological, organisational, environmental context", explanation: "Organisational technology adoption is shaped by technology, organisation and environment factors.", applications: "Firm-level IT/AI adoption", strengths: "Captures multi-level adoption factors", limitations: "Construct operationalisation varies across studies", contexts: "Organisational technology adoption" },
];

async function seedTheories() {
  await db.theory.createMany({ data: THEORIES });
}

const GRANT_OPPORTUNITIES = [
  { title: "Fundamental Research Grant Scheme (FRGS)", agency: "Ministry of Higher Education Malaysia", category: "Fundamental Research", keywords: "artificial intelligence, technology adoption, information systems, SME digitalisation", amount: 150000, description: "Supports fundamental research with theoretical contribution across all disciplines." },
  { title: "Industry-Academia Collaboration Grant", agency: "MOSTI", category: "Applied Research", keywords: "sustainability, manufacturing, green supply chain, industry 4.0", amount: 300000, description: "Funds applied research conducted jointly with industry partners." },
  { title: "University Seed Research Grant", agency: "Meridian International University", category: "Internal Seed Funding", keywords: "entrepreneurship, SME, digitalisation, education technology", amount: 20000, description: "Internal seed funding to develop preliminary data for larger grant applications." },
  { title: "ASEAN Research Collaboration Fund", agency: "ASEAN University Network", category: "Regional Collaboration", keywords: "AI adoption, cross-country, ASEAN, comparative study", amount: 250000, description: "Funds multi-country ASEAN collaborative research projects." },
  { title: "Social Sciences and Humanities Research Grant", agency: "Ministry of Higher Education Malaysia", category: "Social Sciences", keywords: "education technology, student engagement, e-learning, qualitative research", amount: 100000, description: "Supports research in education, social sciences and humanities." },
  { title: "Green Technology Innovation Grant", agency: "Ministry of Natural Resources and Environmental Sustainability", category: "Sustainability", keywords: "sustainability, green supply chain, life cycle assessment, ESG", amount: 400000, description: "Funds innovation in green technology and sustainable practices." },
  { title: "Postgraduate Research Grant Scheme", agency: "Meridian International University", category: "Postgraduate Support", keywords: "PhD, master, thesis, postgraduate", amount: 15000, description: "Supports postgraduate students' thesis-related research costs." },
  { title: "Digital Economy Research Grant", agency: "MDEC", category: "Digital Economy", keywords: "generative AI, chatbot, digital transformation, fintech", amount: 200000, description: "Funds research advancing Malaysia's digital economy agenda." },
];

async function seedGrantOpportunities() {
  await db.grantOpportunity.createMany({
    data: GRANT_OPPORTUNITIES.map((g) => ({ ...g, deadline: new Date(Date.now() + (30 + Math.random() * 150) * 24 * 60 * 60 * 1000) })),
  });
}

async function pickJournals(titleContains: string, take = 1) {
  return db.journal.findMany({ where: { titleLower: { contains: titleContains.toLowerCase() }, status: "Active" }, take });
}

async function seedResearchData(users: Record<string, { id: string; email: string }>) {
  const aisha = users["prof.aisha@mjnavigator.edu"].id;
  const tan = users["dr.tan@mjnavigator.edu"].id;
  const lee = users["dr.lee@mjnavigator.edu"].id;
  const kumar = users["dr.kumar@mjnavigator.edu"].id;
  const siti = users["siti.phd@mjnavigator.edu"].id;
  const farid = users["farid.master@mjnavigator.edu"].id;

  // --- Research Projects ---
  const project1 = await db.researchProject.create({
    data: {
      title: "AI Adoption Readiness Among SMEs in Emerging Markets",
      description: "Examining the antecedents of AI adoption intention among small and medium enterprises in Malaysia.",
      status: "DATA_COLLECTION",
      discipline: "Information Systems",
      keywords: "artificial intelligence, SME, technology adoption",
      completion: 55,
      leaderId: tan,
      startDate: new Date("2025-09-01"),
      members: { create: [{ userId: siti, role: "Co-Researcher" }] },
    },
  });

  const project2 = await db.researchProject.create({
    data: {
      title: "SME Digitalisation and Sustainable Performance",
      description: "Investigating how digitalisation drives sustainable performance among Malaysian SMEs.",
      status: "WRITING",
      discipline: "Entrepreneurship",
      keywords: "SME, digitalisation, sustainability",
      completion: 78,
      leaderId: aisha,
      startDate: new Date("2025-03-01"),
      members: { create: [{ userId: siti, role: "Student" }] },
    },
  });

  const project3 = await db.researchProject.create({
    data: {
      title: "Digital Learning Engagement in Post-Pandemic Higher Education",
      description: "Exploring factors influencing student engagement with digital learning platforms.",
      status: "ANALYSIS",
      discipline: "Education",
      keywords: "e-learning, student engagement, higher education",
      completion: 62,
      leaderId: lee,
      startDate: new Date("2025-01-15"),
    },
  });

  const project4 = await db.researchProject.create({
    data: {
      title: "Green Supply Chain Practices in Manufacturing SMEs",
      description: "Assessing green supply chain adoption and its effect on operational performance.",
      status: "PROPOSAL",
      discipline: "Sustainability",
      keywords: "green supply chain, sustainability, manufacturing",
      completion: 20,
      leaderId: kumar,
      startDate: new Date("2026-02-01"),
    },
  });

  const project5 = await db.researchProject.create({
    data: {
      title: "Generative AI Chatbot Adoption Among University Students",
      description: "Understanding drivers of generative AI chatbot adoption in higher education.",
      status: "IDEA",
      discipline: "Information Systems",
      keywords: "generative AI, chatbot, adoption",
      completion: 8,
      leaderId: farid,
    },
  });

  // Milestones
  await db.milestone.createMany({
    data: [
      { projectId: project1.id, title: "Complete instrument validation", completed: true, completedAt: new Date("2025-11-01"), dueDate: new Date("2025-11-01") },
      { projectId: project1.id, title: "Reach 384 valid responses", completed: false, dueDate: new Date(Date.now() + 20 * 86400000) },
      { projectId: project1.id, title: "Complete PLS-SEM analysis", completed: false, dueDate: new Date(Date.now() + 45 * 86400000) },
      { projectId: project2.id, title: "Submit manuscript to target journal", completed: false, dueDate: new Date(Date.now() + 10 * 86400000) },
      { projectId: project3.id, title: "Complete thematic coding", completed: true, completedAt: new Date("2026-01-10") },
      { projectId: project4.id, title: "Finalise research proposal", completed: false, dueDate: new Date(Date.now() + 15 * 86400000) },
    ],
  });

  // Problem statement for project1
  await db.problemStatement.create({
    data: {
      projectId: project1.id,
      idealSituation: "SMEs in emerging markets should be able to adopt AI technologies at rates comparable to larger enterprises to remain competitive.",
      currentSituation: "AI adoption among SMEs in Malaysia remains significantly lower than among large enterprises.",
      evidence: "Recent industry surveys report fewer than 20% of Malaysian SMEs have adopted any form of AI technology.",
      knowledgeGap: "why perceived readiness alone does not translate into adoption intention among resource-constrained SMEs",
      consequence: "SMEs risk falling further behind in competitiveness and productivity as AI-driven markets evolve.",
      researchResponse: "empirically testing a technology-organisation-environment model of AI adoption readiness among Malaysian SMEs",
      generatedStatement:
        "Ideally, SMEs in emerging markets should be able to adopt AI technologies at rates comparable to larger enterprises to remain competitive. However, in practice, AI adoption among SMEs in Malaysia remains significantly lower than among large enterprises. This is evidenced by recent industry surveys reporting fewer than 20% of Malaysian SMEs have adopted any form of AI technology. Existing literature has yet to fully explain why perceived readiness alone does not translate into adoption intention among resource-constrained SMEs. Left unaddressed, this matters because SMEs risk falling further behind in competitiveness and productivity as AI-driven markets evolve. This study responds to this gap by empirically testing a technology-organisation-environment model of AI adoption readiness among Malaysian SMEs.",
    },
  });

  // Literature items for project1
  await db.literatureItem.createMany({
    data: [
      { projectId: project1.id, userId: tan, articleTitle: "Technology adoption in SMEs: a systematic review", authors: "Alshamaila, Y. et al.", year: 2013, journal: "Journal of Enterprise Information Management", theory: "TOE Framework", method: "Systematic review", variables: "Technology, organisation, environment factors", country: "UK", findings: "TOE factors significantly explain cloud adoption among SMEs.", limitations: "Context limited to cloud computing.", gaps: "Limited application to AI specifically." },
      { projectId: project1.id, userId: tan, articleTitle: "AI adoption intention among manufacturing SMEs", authors: "Chen, L. & Wong, K.", year: 2022, journal: "Technology in Society", theory: "UTAUT", method: "Quantitative survey", variables: "Performance expectancy, effort expectancy, adoption intention", country: "China", findings: "Performance expectancy is the strongest predictor of AI adoption intention.", limitations: "Single-country context, cross-sectional design.", gaps: "Contextual gap — limited evidence from Southeast Asian SMEs." },
      { projectId: project1.id, userId: siti, articleTitle: "Digital readiness and SME performance in emerging economies", authors: "Rahman, F. & Ismail, N.", year: 2021, journal: "Journal of Small Business Management", theory: "Resource-Based View", method: "Mixed methods", variables: "Digital readiness, firm performance", country: "Indonesia", findings: "Digital readiness partially mediates the technology-performance relationship.", limitations: "Sample restricted to urban SMEs.", gaps: "Methodological gap — limited use of PLS-SEM in this context." },
    ],
  });

  // Framework + hypotheses for project1
  const constructs = [
    { id: "iv1", name: "Perceived Readiness", type: "IV" },
    { id: "iv2", name: "Organisational Support", type: "IV" },
    { id: "med1", name: "Perceived Value", type: "Mediator" },
    { id: "mod1", name: "Technological Turbulence", type: "Moderator" },
    { id: "dv1", name: "AI Adoption Intention", type: "DV" },
  ];
  const connections = [
    { fromId: "iv1", toId: "med1", type: "mediation" },
    { fromId: "iv2", toId: "med1", type: "mediation" },
    { fromId: "med1", toId: "dv1", type: "mediation" },
    { fromId: "mod1", toId: "dv1", type: "moderation", moderatorOnEdge: "med1->dv1" },
  ];
  await db.framework.create({
    data: {
      projectId: project1.id,
      userId: tan,
      name: "AI Adoption Readiness Framework",
      constructs: JSON.stringify(constructs),
      connections: JSON.stringify(connections),
      theoryBasis: "Technology-Organisation-Environment (TOE) Framework",
      hypotheses: {
        create: [
          { code: "H1", statement: "Perceived Readiness has a significant positive influence on Perceived Value.", type: "direct", reasoning: "Grounded in TOE, Perceived Readiness is theorised as a direct antecedent of Perceived Value." },
          { code: "H2", statement: "Organisational Support has a significant positive influence on Perceived Value.", type: "direct", reasoning: "Organisational context factors shape perceived value of new technology." },
          { code: "H3", statement: "Perceived Value mediates the relationship between Perceived Readiness and AI Adoption Intention.", type: "mediation", reasoning: "Readiness is expected to influence adoption intention indirectly through perceived value." },
          { code: "H4", statement: "Technological Turbulence moderates the relationship between Perceived Value and AI Adoption Intention.", type: "moderation", reasoning: "The strength of the value-intention relationship is expected to vary with environmental turbulence." },
        ],
      },
    },
  });

  // Data collection tracker + ethics + questionnaire for project1
  await db.dataCollectionTracker.create({
    data: { projectId: project1.id, population: "SME owners/managers in Malaysia", targetSample: 384, invitationsSent: 520, responses: 298, validResponses: 267, rejectedResponses: 31 },
  });
  await db.ethicsApproval.create({
    data: { projectId: project1.id, approvalNumber: "MIU/REC/2025/0142", approvalDate: new Date("2025-08-15"), expiryDate: new Date("2026-08-14"), consentFormOnFile: true, participantInfoSheetOnFile: true },
  });
  await db.questionnaireItem.createMany({
    data: [
      { projectId: project1.id, construct: "Perceived Readiness", item: "My organisation has the technical infrastructure needed to adopt AI.", source: "Adapted from Chen & Wong (2022)", scale: "5-point Likert" },
      { projectId: project1.id, construct: "AI Adoption Intention", item: "I intend to adopt AI technology in my business within the next 12 months.", source: "Adapted from Venkatesh et al. (2003)", scale: "5-point Likert" },
    ],
  });
  await db.analysisRecord.create({
    data: { projectId: project1.id, userId: tan, analysisType: "Reliability", resultSummary: "Cronbach's Alpha for Perceived Readiness = .84, AI Adoption Intention = .89", interpretationNote: "Cronbach's Alpha / Composite Reliability ≥ .70 suggests acceptable internal consistency of the construct's items." },
  });

  // Gap analysis for project2
  const gapRows = [
    { study: "Rahman & Ismail (2021)", context: "Indonesian SMEs", theory: "RBV", method: "Mixed methods", variables: "Digital readiness, performance", findings: "Digital readiness improves performance", limitation: "Small sample size, single country context", gapTypes: ["Population Gap", "Geographical Gap"] },
    { study: "Osei & Boateng (2020)", context: "Ghanaian SMEs", theory: "Dynamic Capabilities", method: "Qualitative case study", variables: "Digital capability, sustainability", findings: "Digital capability supports sustainable practices", limitation: "Findings inconsistent across firm sizes", gapTypes: ["Contradictory Findings", "Methodological Gap"] },
  ];
  await db.gapAnalysis.create({
    data: { projectId: project2.id, sourceText: gapRows.map((r) => `${r.study} | ${r.context} | ${r.theory} | ${r.method} | ${r.variables} | ${r.findings} | ${r.limitation}`).join("\n"), gapMatrix: JSON.stringify(gapRows) },
  });

  // --- Manuscripts ---
  const journalCandidates = await db.journal.findMany({ where: { status: "Active", sourceType: "Journal" }, take: 5 });
  const manuscript1 = await db.manuscript.create({
    data: {
      title: "AI Adoption Readiness Among SMEs: A TOE Perspective",
      projectId: project1.id,
      correspondingAuthorId: tan,
      status: "PEER_REVIEW",
      manuscriptRef: "TIS-2026-0231",
      submissionDate: new Date(Date.now() - 40 * 86400000),
      revisionDeadline: new Date(Date.now() + 12 * 86400000),
      abstract: "This study examines AI adoption readiness among SMEs using a TOE framework...",
    },
  });
  await db.reviewerComment.createMany({
    data: [
      { manuscriptId: manuscript1.id, reviewerNo: 1, comment: "Please clarify the sampling frame used for SME selection.", status: "Open" },
      { manuscriptId: manuscript1.id, reviewerNo: 2, comment: "The discussion section should engage more with contradictory findings in prior literature.", status: "Open" },
    ],
  });

  await db.manuscript.create({
    data: {
      title: "SME Digitalisation and Sustainable Performance: Evidence from Malaysia",
      projectId: project2.id,
      correspondingAuthorId: aisha,
      status: "MINOR_REVISION",
      manuscriptRef: "JSBM-2025-1187",
      submissionDate: new Date(Date.now() - 90 * 86400000),
      revisionDeadline: new Date(Date.now() + 7 * 86400000),
    },
  });

  await db.manuscript.create({
    data: {
      title: "Digital Learning Engagement in Post-Pandemic Higher Education: A Thematic Analysis",
      projectId: project3.id,
      correspondingAuthorId: lee,
      status: "DRAFT",
    },
  });

  await db.manuscript.create({
    data: {
      title: "Exploring Generative AI Chatbot Adoption: A Conceptual Model",
      correspondingAuthorId: farid,
      status: "DRAFT",
      createdAt: new Date(Date.now() - 120 * 86400000),
    },
  });

  // --- Publications ---
  const pubDefs = [
    { title: "Determinants of Cloud Computing Adoption Among Malaysian SMEs", type: "JOURNAL_ARTICLE", indexing: "SCOPUS", journalName: journalCandidates[0]?.title ?? "Journal of Enterprise Information Management", year: 2024, citations: 14, authorId: tan },
    { title: "Entrepreneurial Orientation and SME Performance: A Meta-Analysis", type: "JOURNAL_ARTICLE", indexing: "SCOPUS", journalName: journalCandidates[1]?.title ?? "Journal of Small Business Management", year: 2023, citations: 27, authorId: aisha },
    { title: "Student Engagement in Online Learning: A Systematic Review", type: "JOURNAL_ARTICLE", indexing: "WOS", journalName: "Computers & Education", year: 2023, citations: 19, authorId: lee },
    { title: "Green Supply Chain Practices and Firm Performance", type: "CONFERENCE_PAPER", indexing: "OTHER_INDEXED", journalName: "International Conference on Industrial Engineering", year: 2022, citations: 5, authorId: kumar },
    { title: "Digital Transformation Strategies for SMEs: A Practitioner Guide", type: "BOOK_CHAPTER", indexing: "NON_INDEXED", journalName: "Springer Handbook of SME Management", year: 2022, citations: 3, authorId: aisha },
    { title: "AI Readiness Index: Developing a Measurement Instrument", type: "JOURNAL_ARTICLE", indexing: "SCOPUS", journalName: journalCandidates[2]?.title ?? "Technology in Society", year: 2025, citations: 6, authorId: tan },
    { title: "Sustainability Reporting Practices Among Listed SMEs", type: "JOURNAL_ARTICLE", indexing: "SCOPUS", journalName: journalCandidates[3]?.title ?? "Journal of Cleaner Production", year: 2025, citations: 2, authorId: kumar },
    { title: "Technology Acceptance in Higher Education: A Longitudinal Study", type: "JOURNAL_ARTICLE", indexing: "WOS", journalName: "British Journal of Educational Technology", year: 2024, citations: 11, authorId: lee },
  ];
  for (const p of pubDefs) {
    await db.publication.create({
      data: {
        title: p.title,
        type: p.type,
        indexing: p.indexing,
        journalName: p.journalName,
        year: p.year,
        citations: p.citations,
        authors: { create: { userId: p.authorId, authorOrder: 1 } },
      },
    });
  }

  // --- Grants ---
  await db.grant.createMany({
    data: [
      { title: "AI Adoption Readiness in SMEs — FRGS", fundingAgency: "Ministry of Higher Education Malaysia", category: "Fundamental Research", amountRequested: 150000, amountReceived: 138000, status: "ACTIVE", piId: tan, projectId: project1.id, applicationDate: new Date("2025-04-01") },
      { title: "SME Digitalisation Impact Study", fundingAgency: "Meridian International University", category: "Internal Seed Funding", amountRequested: 20000, amountReceived: 20000, status: "COMPLETED", piId: aisha, projectId: project2.id, applicationDate: new Date("2024-06-01") },
      { title: "Green Supply Chain Innovation Grant", fundingAgency: "MOSTI", category: "Applied Research", amountRequested: 300000, status: "SUBMITTED", piId: kumar, projectId: project4.id, applicationDate: new Date(Date.now() - 20 * 86400000) },
      { title: "Digital Learning Postgraduate Support Grant", fundingAgency: "Meridian International University", category: "Postgraduate Support", amountRequested: 15000, status: "UNDER_EVALUATION", piId: lee, applicationDate: new Date(Date.now() - 10 * 86400000) },
    ],
  });

  // --- Supervision ---
  await db.supervision.create({
    data: { supervisorId: aisha, studentId: siti, programme: "PhD", thesisTitle: "SME Digitalisation and Sustainable Performance in Emerging Markets", stage: "DATA_COLLECTION", comments: { create: [{ comment: "Good progress on instrument validation. Proceed with full data collection." }] } },
  });
  await db.supervision.create({
    data: { supervisorId: tan, studentId: farid, programme: "Master", thesisTitle: "Generative AI Chatbot Adoption Among University Students", stage: "LITERATURE_REVIEW", comments: { create: [{ comment: "Please broaden the literature search to include ASEAN-context studies." }] } },
  });

  // --- Collaboration ---
  await db.collaboration.create({ data: { requesterId: tan, recipientId: kumar, topic: "AI in sustainable manufacturing", message: "Interested in exploring AI applications in your green supply chain work.", status: "PENDING" } });
  await db.collaboration.create({ data: { requesterId: aisha, recipientId: lee, topic: "Digital learning for entrepreneurship education", status: "ACCEPTED" } });

  // --- Journal Watchlist ---
  const activeWatch = await pickJournals("journal of business research", 1);
  const inactiveWatch = await db.journal.findFirst({ where: { status: "Inactive" } });
  if (activeWatch[0]) await db.journalWatchlist.create({ data: { userId: tan, journalId: activeWatch[0].id, category: "AI Research" } });
  if (inactiveWatch) await db.journalWatchlist.create({ data: { userId: tan, journalId: inactiveWatch.id, category: "AI Research", notes: "Was considering this journal — now flagged inactive." } });
  const sustJournal = await pickJournals("sustainability", 1);
  if (sustJournal[0]) await db.journalWatchlist.create({ data: { userId: aisha, journalId: sustJournal[0].id, category: "Sustainability" } });

  // --- Impact / SDG / IP / Consultancy ---
  await db.impactRecord.createMany({
    data: [
      { userId: aisha, projectId: project2.id, type: "Industry Adoption", title: "SME Digital Readiness Toolkit adopted by SME Corp Malaysia", year: 2025 },
      { userId: tan, type: "Media", title: "Featured in The Star on AI adoption in Malaysian SMEs", year: 2025 },
      { userId: kumar, type: "Award", title: "Best Paper Award, International Conference on Industrial Engineering", year: 2022 },
    ],
  });
  await db.sdgLink.createMany({
    data: [
      { projectId: project1.id, sdgNumber: 9 },
      { projectId: project2.id, sdgNumber: 8 },
      { projectId: project2.id, sdgNumber: 9 },
      { projectId: project4.id, sdgNumber: 12 },
      { projectId: project3.id, sdgNumber: 4 },
    ],
  });
  await db.intellectualProperty.create({
    data: { userId: tan, type: "Software", title: "AI Readiness Diagnostic Tool", status: "REGISTERED", filingDate: new Date("2025-05-01") },
  });
  await db.consultancy.create({
    data: { userId: aisha, projectTitle: "SME Digital Transformation Advisory", organisation: "SME Corp Malaysia", industry: "Government Agency", value: 45000, durationMonths: 6, outcomes: "Developed a digital readiness assessment toolkit used by over 200 SMEs." },
  });

  // --- Calendar events ---
  await db.calendarEvent.createMany({
    data: [
      { userId: tan, title: "Revision resubmission — TIS manuscript", type: "Revision", eventDate: new Date(Date.now() + 12 * 86400000) },
      { userId: aisha, title: "Minor revision — JSBM manuscript", type: "Revision", eventDate: new Date(Date.now() + 7 * 86400000) },
      { userId: kumar, title: "MOSTI grant evaluation panel", type: "Grant", eventDate: new Date(Date.now() + 25 * 86400000) },
      { userId: aisha, title: "Supervisory committee meeting — Siti", type: "Meeting", eventDate: new Date(Date.now() + 5 * 86400000) },
    ],
  });

  // --- Notifications ---
  await db.notification.createMany({
    data: [
      { userId: tan, title: "Reviewer comments received", message: "2 reviewer comments received for TIS-2026-0231.", type: "DEADLINE" },
      { userId: aisha, title: "Manuscript revision due soon", message: "Minor revision for JSBM manuscript due in 7 days.", type: "DEADLINE" },
    ],
  });
}

async function main() {
  console.log("Seeding Scopus dataset...");
  await seedScopus();

  console.log("Seeding organisation structure...");
  const org = await seedOrganisation();

  console.log("Seeding demo users...");
  const users = await seedUsers(org);

  console.log("Seeding theory library...");
  await seedTheories();

  console.log("Seeding grant opportunities...");
  await seedGrantOpportunities();

  console.log("Seeding demo research data...");
  await seedResearchData(users);

  console.log("Seed complete.");
}

main()
  .catch((e) => {
    console.error(e);
    process.exit(1);
  })
  .finally(async () => {
    await db.$disconnect();
  });
