% BMS_Core obtains calibration and constant values from
% Reference/DataDictionary/BMS_DataDictionary.sldd.

sltest.testmanager.load(fullfile(currentProject().RootFolder, ...
    'TestHarness', 'Tests', 'BMS_Core_FaultManagementTests.mldatx'));
