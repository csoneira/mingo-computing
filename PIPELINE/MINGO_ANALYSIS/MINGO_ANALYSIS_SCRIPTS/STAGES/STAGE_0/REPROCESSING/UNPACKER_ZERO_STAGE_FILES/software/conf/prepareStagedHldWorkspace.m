% Prepare a private runtime for one already sealed, explicitly selected HLD.
% The caller must establish closure and ownership, and provision a private
% copy and exact lookup files. This function does not certify remote closure.
function [sysPath, inputHld] = prepareStagedHldWorkspace(softwareHome, selectedHld)
    workspace = getenv('MINGO_HLD_WORKSPACE');
    if isempty(regexp(workspace, '^/[A-Za-z0-9_./-]+$', 'once')) || ...
            ~strcmp(canonicalize_file_name(workspace), workspace)
        error('HLD staged mode requires an existing absolute canonical workspace without shell metacharacters');
    end
    softwareHome = canonicalize_file_name(softwareHome);
    locations = strfind(softwareHome, '/PIPELINE/');
    if isempty(locations)
        error('HLD staged mode cannot identify checkout boundary');
    end
    checkout = softwareHome(1:locations(1)-1);
    if strcmp(workspace, checkout) || strncmp(workspace, [checkout '/'], length(checkout)+1) || ...
            strncmp(checkout, [workspace '/'], length(workspace)+1)
        error('HLD staged workspace must be external and disjoint from checkout');
    end
    if isempty(regexp(selectedHld, '^mi0[1-4][0-9]{11}\.hld$', 'once'))
        error('Invalid selected HLD workspace identity');
    end
    contents = sort(setdiff(readdir(workspace), {'.', '..'}));
    if ~isequal(contents(:), {'input'; 'lookUpTables'})
        error('HLD staged workspace requires only fresh input and lookUpTables directories');
    end
    inputDir = [workspace '/input'];
    lookupDir = [workspace '/lookUpTables'];
    for directory = {inputDir, lookupDir}
        path = directory{1};
        if ~isfolder(path) || ~strcmp(canonicalize_file_name(path), path)
            error('HLD staged workspace refuses aliased directories');
        end
    end
    names = setdiff(readdir(inputDir), {'.', '..'});
    if numel(names) ~= 1 || ~strcmp(names{1}, selectedHld)
        error('HLD staged workspace requires one exact input HLD');
    end
    inputHld = [inputDir '/' selectedHld];
    checkRegular(inputHld);
    lookupNames = setdiff(readdir(lookupDir), {'.', '..'});
    stationExporter = ['mingo0' selectedHld(4) 'export2asic.m'];
    exportPolicy = getenv('MINGO_HLD_EXPORT_POLICY');
    if ~isempty(exportPolicy) && ~strcmp(exportPolicy, 'legacy-common-if-missing')
        error('Invalid explicit HLD export policy');
    end
    if ~ismember(stationExporter, lookupNames) && strcmp(exportPolicy, 'legacy-common-if-missing')
        stationExporter = 'mingo01export2asic.m';
    end
    required = {'lookUpTables_RPC.m'; 'timeCalibrationParametersC001.mat'; stationExporter};
    if ~all(ismember(required, lookupNames))
        error('HLD staged workspace lacks exact station lookup/calibration files');
    end
    for i=1:numel(lookupNames)
        name = lookupNames{i};
        if isempty(regexp(name, '^[A-Za-z0-9_-]+\.(m|mat)$', 'once'))
            error('Invalid staged lookup filename');
        end
        checkRegular([lookupDir '/' name]);
    end
    sysPath = [workspace '/system/'];
    [ok, message] = mkdir([sysPath 'lookUpTables']);
    if ~ok
        error(['Cannot initialize staged system: ' message]);
    end
    for i=1:numel(lookupNames)
        name = lookupNames{i};
        [ok, message] = copyfile([lookupDir '/' name], [sysPath 'lookUpTables/' name]);
        if ~ok
            error(['Cannot copy staged lookup: ' message]);
        end
    end
end

function checkRegular(path)
    [info, err] = lstat(path);
    if err ~= 0 || ~S_ISREG(info.mode) || info.size <= 0 || ...
            info.nlink ~= 1 || ~strcmp(canonicalize_file_name(path), path)
        error(['HLD staged workspace requires private nonempty regular file: ' path]);
    end
end
