# 
# Usage: To re-create this platform project launch xsct with below options.
# xsct C:\Users\plevri\Vitis\VitisWorkspace_first\base_project\platform.tcl
# 
# OR launch xsct and run below command.
# source C:\Users\plevri\Vitis\VitisWorkspace_first\base_project\platform.tcl
# 
# To create the platform in a different location, modify the -out option of "platform create" command.
# -out option specifies the output directory of the platform project.

platform create -name {base_project}\
-hw {C:\Users\plevri\Vitis\VitisWorkspace_first\design_1_wrapper.xsa}\
-proc {ps7_cortexa9_0} -os {standalone} -out {C:/Users/plevri/Vitis/VitisWorkspace_first}

platform write
platform generate -domains 
platform generate
platform generate -domains 
platform generate -domains freertos_domain 
platform generate -domains freertos_domain 
platform generate -domains freertos_domain 
platform generate -domains freertos_domain 
platform generate -domains freertos_domain 
platform generate -domains freertos_domain 
platform active {base_project}
platform generate -domains freertos_domain 
platform active {base_project}
