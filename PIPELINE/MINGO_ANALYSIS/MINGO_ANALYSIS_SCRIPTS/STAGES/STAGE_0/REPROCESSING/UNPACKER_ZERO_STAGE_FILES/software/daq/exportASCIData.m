% Purpose: Export ASCI Data for the legacy unpacker.

function exportASCIData(inputvars)



inPath        = inputvars{1};
outPath       = inputvars{2};
zipOutput     = inputvars{3};
lookUpTables  = inputvars{4};
systemName    = inputvars{5};

if ~isempty(lookUpTables)
    if lookUpTables(end) ~= filesep
        lookUpTables = [lookUpTables filesep];
    end
end

s = dir([inPath '*.mat']);
stagedExport = strcmp(getenv('MINGO_HLD_STAGED_EXPORT'), '1');
if stagedExport
    expectedMat = getenv('MINGO_HLD_SOURCE_MAT');
    if length(s) ~= 1 || isempty(expectedMat) || ~strcmp(s(1).name, expectedMat)
        error('HLD staged export requires exactly the selected source MAT');
    end
    if zipOutput
        error('HLD staged export requires uncompressed DAT output');
    end
end
load([inPath s(1).name]);

name2Open  = [s(1).name(1:end-4) '.dat'];
file2Open = [outPath name2Open];
if stagedExport
    file2Open = [outPath '.' name2Open '.hld-stage'];
    if exist(file2Open, 'file') ~= 0 || exist([outPath name2Open], 'file') ~= 0
        error('HLD staged export destination already exists');
    end
end

exportScript = [lookUpTables systemName 'export2asic.m'];
if exist(exportScript,'file') ~= 2
    if stagedExport && ~strcmp(getenv('MINGO_HLD_EXPORT_POLICY'), 'legacy-common-if-missing')
        error(['HLD staged export requires the exact station script: ' exportScript]);
    end
    fallbackScript = [lookUpTables 'mingo01export2asic.m'];
    warning(['exportASCIData: missing script ' exportScript '.']);
    if exist(fallbackScript,'file') == 2
        warning(['exportASCIData: falling back to ' fallbackScript '.']);
        exportScript = fallbackScript;
    else
        error(['exportASCIData: unable to locate export2asic script for ' systemName '.']);
    end
end

openFile;
run(exportScript);

if stagedExport
    [writeMessage, writeError] = ferror(fp);
    closeStatus = fclose(fp);
    if writeError ~= 0 || closeStatus ~= 0
        error(['HLD DAT export write or close failed: ' writeMessage]);
    end
else
    closeStatus = fclose(fp);
    if closeStatus ~= 0
        error('HLD DAT export close failed');
    end
end

if stagedExport
    % A separate checked publisher must fsync and no-clobber publish this
    % closed stage, then emit an exact output receipt. Never route a stage.
    return
end

if zipOutput
    [~, ~] = system(['cd ' outPath '; tar -czvf ./'  name2Open '.tar.gz ./' name2Open ';cd -']);
    [~, ~] = system(['rm -r ' file2Open]);
end

return
