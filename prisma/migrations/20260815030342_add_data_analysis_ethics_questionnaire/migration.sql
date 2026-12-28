-- CreateTable
CREATE TABLE "DataCollectionTracker" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "projectId" TEXT NOT NULL,
    "population" TEXT,
    "targetSample" INTEGER NOT NULL DEFAULT 0,
    "invitationsSent" INTEGER NOT NULL DEFAULT 0,
    "responses" INTEGER NOT NULL DEFAULT 0,
    "validResponses" INTEGER NOT NULL DEFAULT 0,
    "rejectedResponses" INTEGER NOT NULL DEFAULT 0,
    "updatedAt" DATETIME NOT NULL,
    CONSTRAINT "DataCollectionTracker_projectId_fkey" FOREIGN KEY ("projectId") REFERENCES "ResearchProject" ("id") ON DELETE CASCADE ON UPDATE CASCADE
);

-- CreateTable
CREATE TABLE "AnalysisRecord" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "projectId" TEXT NOT NULL,
    "userId" TEXT NOT NULL,
    "analysisType" TEXT NOT NULL,
    "resultSummary" TEXT NOT NULL,
    "interpretationNote" TEXT,
    "createdAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "AnalysisRecord_projectId_fkey" FOREIGN KEY ("projectId") REFERENCES "ResearchProject" ("id") ON DELETE CASCADE ON UPDATE CASCADE
);

-- CreateTable
CREATE TABLE "EthicsApproval" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "projectId" TEXT NOT NULL,
    "approvalNumber" TEXT,
    "approvalDate" DATETIME,
    "expiryDate" DATETIME,
    "consentFormOnFile" BOOLEAN NOT NULL DEFAULT false,
    "participantInfoSheetOnFile" BOOLEAN NOT NULL DEFAULT false,
    "notes" TEXT,
    "updatedAt" DATETIME NOT NULL,
    CONSTRAINT "EthicsApproval_projectId_fkey" FOREIGN KEY ("projectId") REFERENCES "ResearchProject" ("id") ON DELETE CASCADE ON UPDATE CASCADE
);

-- CreateTable
CREATE TABLE "QuestionnaireItem" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "projectId" TEXT NOT NULL,
    "construct" TEXT NOT NULL,
    "definition" TEXT,
    "item" TEXT NOT NULL,
    "source" TEXT,
    "scale" TEXT NOT NULL DEFAULT '5-point Likert',
    "createdAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "QuestionnaireItem_projectId_fkey" FOREIGN KEY ("projectId") REFERENCES "ResearchProject" ("id") ON DELETE CASCADE ON UPDATE CASCADE
);

-- CreateIndex
CREATE UNIQUE INDEX "DataCollectionTracker_projectId_key" ON "DataCollectionTracker"("projectId");

-- CreateIndex
CREATE UNIQUE INDEX "EthicsApproval_projectId_key" ON "EthicsApproval"("projectId");
