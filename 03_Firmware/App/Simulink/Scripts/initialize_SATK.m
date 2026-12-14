% Initialize the Simulink Agentic Toolkit for each MATLAB session.
satkRoot = fullfile(getenv('USERPROFILE'), '.matlab', ...
    'agentic-toolkits', 'simulink');

if ~isfolder(satkRoot)
    error('BMS:Startup:SATKNotFound', ...
        'Simulink Agentic Toolkit directory not found: %s', satkRoot);
end

addpath(satkRoot);
satk_initialize;

clear satkRoot
