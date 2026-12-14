% Initialize parameters required by the BMS Simulink models.
proj = currentProject;
paramsFile = fullfile(proj.RootFolder, 'Scripts', 'BMS_Core_Params.m');

if ~isfile(paramsFile)
    error('BMS:ProjectStartup:ParamsFileNotFound', ...
        'BMS model parameter file not found: %s', paramsFile);
end

run(paramsFile);
