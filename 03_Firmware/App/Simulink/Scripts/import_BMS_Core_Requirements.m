% Import BMS_Core main-state-machine requirements and create implementation links.

proj = currentProject;
simulinkRoot = proj.RootFolder;
requirementDir = fullfile(simulinkRoot, 'Requirement');
requirementDocDir = fullfile(requirementDir, 'Document');
requirementDoc = fullfile(requirementDocDir, ...
    'BMS_Core_MainStateMachine_Requirements.md');
requirementSetDir = fullfile(requirementDir, 'Sets');
requirementFile = fullfile(requirementSetDir, ...
    'BMS_Core_MainStateMachine_Requirements.slreqx');
modelName = 'BMS_Core';

if ~isfile(requirementDoc)
    error('BMS:Requirements:DocumentNotFound', ...
        'Requirement document not found: %s', requirementDoc);
end

addPath(proj, 'Requirement');
if ~isfolder(requirementSetDir)
    mkdir(requirementSetDir);
end
addPath(proj, 'Requirement/Sets');
addFile(proj, 'Requirement/Document/BMS_Core_MainStateMachine_Requirements.md');

load_system(modelName);

if isfile(requirementFile)
    reqSet = slreq.load(requirementFile);
else
    reqSet = slreq.new(requirementFile);
end

lines = readlines(requirementDoc);
requirementCount = 0;

for lineIndex = 1:numel(lines)
    fields = strtrim(split(lines(lineIndex), '|'));
    if numel(fields) < 4
        continue;
    end

    idToken = regexp(lines(lineIndex), ...
        '^\|\s*`(REQ_BMS_APP_\d{3})`\s*\|\s*Draft\s*\|', ...
        'tokens', 'once');
    if isempty(idToken)
        continue;
    end
    requirementId = string(idToken{1});

    summary = fields(4);
    if numel(fields) >= 5
        rationale = fields(5);
    else
        rationale = "";
    end

    req = find(reqSet, Id=requirementId);
    if isempty(req)
        req = add(reqSet, ...
            Id=requirementId, ...
            Summary=summary, ...
            Description="由需求文档导入：" + requirementDoc);
    else
        req.Summary = summary;
        req.Description = "由需求文档导入：" + requirementDoc;
    end

    req.Rationale = rationale;
    req.Type = "Functional";
    req.Keywords = ["draft", "BMS", "state-machine", "auto-generated"];
    requirementCount = requirementCount + 1;
end

save(reqSet);
addFile(proj, 'Requirement/Sets/BMS_Core_MainStateMachine_Requirements.slreqx');

implementationMap = {
    "REQ_BMS_APP_016", ["9:29"];
    "REQ_BMS_APP_017", ["9:36"];
    "REQ_BMS_APP_018", ["9:37"];
    "REQ_BMS_APP_019", ["9:56", "9:38", "9:40", "9:32"];
    "REQ_BMS_APP_020", ["9:62", "9:42", "9:32"];
    "REQ_BMS_APP_021", ["9:29", "9:39"];
    "REQ_BMS_APP_022", ["9"];
    "REQ_BMS_APP_043", ["9:43"];
    "REQ_BMS_APP_044", ["9:44"];
    "REQ_BMS_APP_045", ["9:45"];
    "REQ_BMS_APP_046", ["9:45"];
    "REQ_BMS_APP_047", ["9:31", "9:29"];
    "REQ_BMS_APP_061", ["9"];
    "REQ_BMS_APP_062", ["9"];
    "REQ_BMS_APP_063", ["9"];
    "REQ_BMS_APP_064", ["9"];
    "REQ_BMS_APP_065", ["9:29"];
    "REQ_BMS_APP_066", ["9:29"];
    "REQ_BMS_APP_067", ["9:30"];
    "REQ_BMS_APP_068", ["9:39"];
    "REQ_BMS_APP_069", ["9:31"];
    "REQ_BMS_APP_070", ["9:51", "9:46"];
    "REQ_BMS_APP_071", ["9:62", "9:42"];
    "REQ_BMS_APP_072", ["9:32"];
    "REQ_BMS_APP_073", ["9:29", "9:39", "9:31"];
    "REQ_BMS_APP_074", ["9"]
};

newLinkCount = 0;
for mapIndex = 1:size(implementationMap, 1)
    req = find(reqSet, Id=implementationMap{mapIndex, 1});
    if isempty(req)
        error('BMS:Requirements:RequirementNotFound', ...
            'Requirement not found after import: %s', ...
            implementationMap{mapIndex, 1});
    end

    if ~isempty(inLinks(req))
        continue;
    end

    targetSids = implementationMap{mapIndex, 2};
    for targetIndex = 1:numel(targetSids)
        modelSid = modelName + ":" + targetSids(targetIndex);
        modelElement = Simulink.ID.getHandle(modelSid);
        link = slreq.createLink(modelElement, req);
        save(linkSet(link));
        newLinkCount = newLinkCount + 1;
    end
end

save(reqSet);
fprintf('Imported %d requirements and created %d implementation links.\n', ...
    requirementCount, newLinkCount);
