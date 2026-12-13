% Purpose: Configure software for the legacy Stage-0 unpacker.

%% Configuration
clear all;close all;

run('./conf/initConf.m');
[status, RPCRUNMODE] = system('echo $RPCRUNMODE');

disp(['unpackingContinous.m --> Current HOME used: ' HOME]);  % <-- Echo HOME to stdout/log

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
run([HOME 'software/conf/loadGeneralConf.m']);

%% Load configuration
stagedExport = strcmp(getenv('MINGO_HLD_STAGED_EXPORT'), '1');
if stagedExport
    selectedHld = getenv('MINGO_HLD_SELECTED');
    expectedMat = getenv('MINGO_HLD_SOURCE_MAT');
    if ~strcmp(strtrim(RPCRUNMODE), 'oneRun') || isempty(regexp(selectedHld, '^mi0[1-4][0-9]{11}\.hld

b = conf.bar;
%
%
message2log = ['***************************************************************'];
disp(message2log);
write2log(conf.logs,message2log,'   ','syslog',OS);
message2log = ['*** Starting unpacking'];
disp(message2log);
write2log(conf.logs,message2log,'   ','syslog',OS);

while 1
    if  0 %% Copy files from daq

        message2log = ['*** Starting the copy of daq files.'];
        disp(message2log);
        write2log(conf.logs,message2log,'   ','syslog',OS);

        for i=1:size(conf.daq,2)
            %Read device is it is active and readable
            active   = conf.daq(i).active;
            readable = conf.daq(i).readable;

            %if active, readable
            if active & readable
                %Go to read
                remoteAccessActive = conf.daq(i).rAccess.active;
                localAccessActive  = conf.daq(i).lAccess.active;
                if remoteAccessActive
                    ip         = conf.daq(i).rAccess.IP;
                    user       = conf.daq(i).rAccess.user;
                    key        = conf.daq(i).rAccess.key;
                    daqPath = conf.daq(i).rAccess.remotePath;
                    localPath  = conf.daq(i).unpacking.path.rawDataDat;
                    fileExt    = conf.daq(i).rAccess.fileExt;
                    port       = conf.daq(i).rAccess.port;
                    logs       = conf.logs;
                    scpLastDoneAndMove(ip,user,key,daqPath,localPath,port,fileExt,logs,OS);
                elseif localAccessActive
                    daqPath       = conf.daq(i).lAccess.path;
                    localPath  = conf.daq(i).unpacking.path.rawDataDat;
                    fileExt    = conf.daq(i).lAccess.fileExt;
                    zip        = conf.daq(i).lAccess.zip;
                    logs       = conf.logs;
                    cpLastCloseAndMove(daqPath,localPath,fileExt,zip,logs,OS);
                else
                    disp('not implemented for the moment');
                end
            end
        end
    end

    if 1 %% Unpack files
        message2log = ['*** Starting the unpacking of daq files.'];
        disp(message2log);
        write2log(conf.logs,message2log,'   ','syslog',OS);

        for i=1:size(conf.daq,2)
            %Convert to mat files
            active   = conf.daq(i).active;
            readable = conf.daq(i).readable;
            %if active, readable
            if active & readable
                %Go to read
                inPath        =  conf.daq(i).unpacking.path.rawDataDat;
                outPath       =  conf.daq(i).unpacking.path.rawDataMat;
                fileType      =  conf.daq(i).unpacking.fileExt;
                TRB           =  conf.daq(i).TRB3;
                bufferSize    =  conf.daq(i).unpacking.bufferSize;
                
                writeTDCCal   = conf.daq(i).unpacking.writeTDCCal;
                keepHLDs      =  conf.daq(i).unpacking.keepHLDs;
                
                zipFiles      =  conf.daq(i).unpacking.zipFiles;
                downScale     =  conf.daq(i).unpacking.downScale;

                if conf.daq(i).active
                    tmpRaw2varPath = unpackerTRB3LunchContinuous({conf,inPath,outPath,fileType,TRB,bufferSize,writeTDCCal,keepHLDs,zipFiles,downScale});
                elseif 0
                    keyboard
                else
                    keyboard
                end
            end
        end
    end


    if ~strcmp(tmpRaw2varPath,'none') %% raw 2 var
        message2log = ['*** Starting the convertion from raw 2 var.'];
        disp(message2log);
        write2log(conf.logs,message2log,'   ','syslog',OS);

        for i=1:size(conf.daq,2)
            %Convert to mat files
            active   = conf.daq(i).active;
            readable = conf.daq(i).readable;
            %if active, readable
            if active & readable
                %Go to read
                inPath        =  [conf.daq(i).unpacking.path.rawDataMat tmpRaw2varPath b];
                outPath       =  [conf.daq(i).raw2var.path.varData tmpRaw2varPath b];mkdirOS(outPath,OS,0);
                for j=1:size(conf.daq(i).raw2var.lookUpTables,2)
                    lookUpTables{j}  =  [conf.daq(i).raw2var.path.lookUpTables conf.daq(i).raw2var.lookUpTables{j}];
                end
                keepRawFiles  =  conf.daq(i).raw2var.keepRawFiles;
                if stagedExport
                    keepRawFiles = 1;
                end
                logs          =  conf.logs;

                if conf.daq(i).active
                    TRBs = conf.daq(i).TRB3;
                    raw2varContinuous(inPath,outPath,TRBs,lookUpTables,keepRawFiles,INTERPRETER,logs,OS);
                    if stagedExport
                        privateMats = dir([outPath '*.mat']);
                        if size(privateMats,1) ~= 1 || ~strcmp(privateMats(1).name, expectedMat)
                            error('HLD staged raw-to-variable MAT identity mismatch');
                        end
                    end
                    if ~stagedExport
                        if exist([inPath 'TDCCal/'],'dir')
                            mkdirOS([inPath '../TDCCal/'],OS,0);
                            mvOS([inPath 'TDCCal/'],[inPath '../TDCCal/'],'*.*',OS)
                        end
                        [~, ~] = system(['rm -r ' inPath]);
                    end
                elseif 0
                    keyboard
                else
                    keyboard
                end
            end
        end
    end


    if ~strcmp(tmpRaw2varPath,'none')
        for i=1:size(conf.daq,2)
            %%% Export if necessary to Asci
            if(conf.daq(i).var2cal.exportAsci == 1)
                message2log = ['Exporting data to asci.'];
                disp(message2log);write2log(conf.logs,message2log,'   ','syslog',OS);

                inPath           = [conf.daq(i).raw2var.path.varData tmpRaw2varPath b];
                outPath          =  conf.daq(i).var2cal.exportAsciPath;
                zipOutput        = conf.daq(i).var2cal.zipAsci;
                lookUpTablesPath = conf.daq(i).var2cal.path.lookUpTables;
                systemName       = conf.SYSTEM;

                exportASCIData({inPath,outPath,zipOutput,lookUpTablesPath,systemName});
            end

            %%% Just move the data to var folder folder
            if ~stagedExport
                inPath      =  outPath;
                mvOS([conf.daq(i).raw2var.path.varData tmpRaw2varPath b],[conf.daq(i).raw2var.path.varData tmpRaw2varPath b '../'],'*.*',OS);
                [~, ~] = system(['rm -r ' conf.daq(i).raw2var.path.varData tmpRaw2varPath]);
            end
            message2log = ['***************************************************************'];
            disp(message2log);write2log(conf.logs,message2log,'   ','syslog',OS);
        end
    end

    if strfind(RPCRUNMODE,'oneRun')
        disp('System configured to run one. Exiting.')
        break
    end
    disp('Waiting 5 seconds for new files');
    pause(5);

end

message2log = ['***************************************************************'];
disp(message2log);
write2log(conf.logs,message2log,'   ','syslog',OS);
, 'once')) || ~strcmp(expectedMat, [selectedHld(1:end-4) '.mat'])
        error('HLD staged mode requires one selected HLD/MAT and oneRun');
    end
    selectedStation = ['mingo0' selectedHld(4)];
    if ~strcmp(SYSTEMNAME, selectedStation)
        error('HLD staged mode station identity mismatch');
    end
    % Select private runtime BEFORE loadConfiguration creates directories,
    % logs and a configuration snapshot. HOME remains the software location.
    [SYS, inputHld] = prepareStagedHldWorkspace(HOME, selectedHld);
end
conf = initSystem();
conf = loadConfiguration({conf,HOSTNAME,SYSTEMNAME,HOME,SYS,INTERPRETER,OS});
if stagedExport
    if size(conf.daq,2) ~= 1 || ~conf.daq(1).active || ~conf.daq(1).readable || ...
            ~conf.daq(1).var2cal.exportAsci || conf.daq(1).var2cal.zipAsci
        error('HLD staged mode requires exactly one active selected station and uncompressed export');
    end
    % Move only the private input copy into the decoder's private directory.
    % The external closed producer source is retained by the caller.
    destination = [conf.daq(1).unpacking.path.rawDataDat selectedHld];
    if exist(destination, 'file')
        error('HLD staged decoder input already exists');
    end
    [ok, message] = movefile(inputHld, destination);
    if ~ok
        error(['Cannot stage selected HLD for decoder: ' message]);
    end
end

b = conf.bar;
%
%
message2log = ['***************************************************************'];
disp(message2log);
write2log(conf.logs,message2log,'   ','syslog',OS);
message2log = ['*** Starting unpacking'];
disp(message2log);
write2log(conf.logs,message2log,'   ','syslog',OS);

while 1
    if  0 %% Copy files from daq

        message2log = ['*** Starting the copy of daq files.'];
        disp(message2log);
        write2log(conf.logs,message2log,'   ','syslog',OS);

        for i=1:size(conf.daq,2)
            %Read device is it is active and readable
            active   = conf.daq(i).active;
            readable = conf.daq(i).readable;

            %if active, readable
            if active & readable
                %Go to read
                remoteAccessActive = conf.daq(i).rAccess.active;
                localAccessActive  = conf.daq(i).lAccess.active;
                if remoteAccessActive
                    ip         = conf.daq(i).rAccess.IP;
                    user       = conf.daq(i).rAccess.user;
                    key        = conf.daq(i).rAccess.key;
                    daqPath = conf.daq(i).rAccess.remotePath;
                    localPath  = conf.daq(i).unpacking.path.rawDataDat;
                    fileExt    = conf.daq(i).rAccess.fileExt;
                    port       = conf.daq(i).rAccess.port;
                    logs       = conf.logs;
                    scpLastDoneAndMove(ip,user,key,daqPath,localPath,port,fileExt,logs,OS);
                elseif localAccessActive
                    daqPath       = conf.daq(i).lAccess.path;
                    localPath  = conf.daq(i).unpacking.path.rawDataDat;
                    fileExt    = conf.daq(i).lAccess.fileExt;
                    zip        = conf.daq(i).lAccess.zip;
                    logs       = conf.logs;
                    cpLastCloseAndMove(daqPath,localPath,fileExt,zip,logs,OS);
                else
                    disp('not implemented for the moment');
                end
            end
        end
    end

    if 1 %% Unpack files
        message2log = ['*** Starting the unpacking of daq files.'];
        disp(message2log);
        write2log(conf.logs,message2log,'   ','syslog',OS);

        for i=1:size(conf.daq,2)
            %Convert to mat files
            active   = conf.daq(i).active;
            readable = conf.daq(i).readable;
            %if active, readable
            if active & readable
                %Go to read
                inPath        =  conf.daq(i).unpacking.path.rawDataDat;
                outPath       =  conf.daq(i).unpacking.path.rawDataMat;
                fileType      =  conf.daq(i).unpacking.fileExt;
                TRB           =  conf.daq(i).TRB3;
                bufferSize    =  conf.daq(i).unpacking.bufferSize;
                
                writeTDCCal   = conf.daq(i).unpacking.writeTDCCal;
                keepHLDs      =  conf.daq(i).unpacking.keepHLDs;
                
                zipFiles      =  conf.daq(i).unpacking.zipFiles;
                downScale     =  conf.daq(i).unpacking.downScale;

                if conf.daq(i).active
                    tmpRaw2varPath = unpackerTRB3LunchContinuous({conf,inPath,outPath,fileType,TRB,bufferSize,writeTDCCal,keepHLDs,zipFiles,downScale});
                elseif 0
                    keyboard
                else
                    keyboard
                end
            end
        end
    end


    if ~strcmp(tmpRaw2varPath,'none') %% raw 2 var
        message2log = ['*** Starting the convertion from raw 2 var.'];
        disp(message2log);
        write2log(conf.logs,message2log,'   ','syslog',OS);

        for i=1:size(conf.daq,2)
            %Convert to mat files
            active   = conf.daq(i).active;
            readable = conf.daq(i).readable;
            %if active, readable
            if active & readable
                %Go to read
                inPath        =  [conf.daq(i).unpacking.path.rawDataMat tmpRaw2varPath b];
                outPath       =  [conf.daq(i).raw2var.path.varData tmpRaw2varPath b];mkdirOS(outPath,OS,0);
                for j=1:size(conf.daq(i).raw2var.lookUpTables,2)
                    lookUpTables{j}  =  [conf.daq(i).raw2var.path.lookUpTables conf.daq(i).raw2var.lookUpTables{j}];
                end
                keepRawFiles  =  conf.daq(i).raw2var.keepRawFiles;
                logs          =  conf.logs;

                if conf.daq(i).active
                    TRBs = conf.daq(i).TRB3;
                    raw2varContinuous(inPath,outPath,TRBs,lookUpTables,keepRawFiles,INTERPRETER,logs,OS);
                    if stagedExport
                        privateMats = dir([outPath '*.mat']);
                        if size(privateMats,1) ~= 1 || ~strcmp(privateMats(1).name, expectedMat)
                            error('HLD staged raw-to-variable MAT identity mismatch');
                        end
                    end
                    if exist([inPath 'TDCCal/'],'dir')
                        mkdirOS([inPath '../TDCCal/'],OS,0);
                        mvOS([inPath 'TDCCal/'],[inPath '../TDCCal/'],'*.*',OS)
                    end
                    [~, ~] = system(['rm -r ' inPath]);
                elseif 0
                    keyboard
                else
                    keyboard
                end
            end
        end
    end


    if ~strcmp(tmpRaw2varPath,'none')
        for i=1:size(conf.daq,2)
            %%% Export if necessary to Asci
            if(conf.daq(i).var2cal.exportAsci == 1)
                message2log = ['Exporting data to asci.'];
                disp(message2log);write2log(conf.logs,message2log,'   ','syslog',OS);

                inPath           = [conf.daq(i).raw2var.path.varData tmpRaw2varPath b];
                outPath          =  conf.daq(i).var2cal.exportAsciPath;
                zipOutput        = conf.daq(i).var2cal.zipAsci;
                lookUpTablesPath = conf.daq(i).var2cal.path.lookUpTables;
                systemName       = conf.SYSTEM;

                exportASCIData({inPath,outPath,zipOutput,lookUpTablesPath,systemName});
            end

            %%% Just move the data to var folder folder
            inPath      =  outPath;
            mvOS([conf.daq(i).raw2var.path.varData tmpRaw2varPath b],[conf.daq(i).raw2var.path.varData tmpRaw2varPath b '../'],'*.*',OS);

            [~, ~] = system(['rm -r ' conf.daq(i).raw2var.path.varData tmpRaw2varPath]);
            message2log = ['***************************************************************'];
            disp(message2log);write2log(conf.logs,message2log,'   ','syslog',OS);
        end
    end

    if strfind(RPCRUNMODE,'oneRun')
        disp('System configured to run one. Exiting.')
        break
    end
    disp('Waiting 5 seconds for new files');
    pause(5);

end

message2log = ['***************************************************************'];
disp(message2log);
write2log(conf.logs,message2log,'   ','syslog',OS);
