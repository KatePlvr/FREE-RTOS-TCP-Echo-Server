TCP Echo Server — Eclypse Z7 / Vitis Classic 2023.1

Τι έχει δημιουργηθεί
-------------------
Platform: base_project
Domain: freertos_domain / freertos10_xilinx / ps7_cortexa9_0
Εφαρμογή: tcp_echo_server
Βιβλιοθήκη δικτύου: lwIP 2.1.3, Socket API, IPv4, στατική IP
Board: 10.10.10.110
PC (TP-LINK / Ethernet 2): 10.10.10.101
Μάσκα: 255.255.255.0
Gateway: 0.0.0.0 — επικοινωνία μόνο στο τοπικό subnet
TCP port: 7
MAC: 02:00:00:00:00:6e — τοπικά εκχωρημένη, πρέπει να είναι μοναδική στο LAN
UART του συγκεκριμένου board: COM7, 115200 baud, 8N1, χωρίς flow control
JTAG serial του συγκεκριμένου board: 210393AD763CA

Το υπάρχον standalone_domain διατηρείται. Το FreeRTOS domain είναι
εναλλακτικό περιβάλλον λογισμικού για τον ίδιο ARM, όχι δεύτερο πρόγραμμα
που τρέχει ταυτόχρονα στο ίδιο core.

Βασικά αρχεία εφαρμογής
----------------------
tcp_echo_server/src/main.c:
  Reset του Ethernet PHY στο MIO9, έναρξη FreeRTOS/lwIP, Ethernet RX και
  παρακολούθηση link. Ο server ξεκινά αφού υπάρχει Ethernet link.
tcp_echo_server/src/echo.c:
  TCP listener και έως 4 ταυτόχρονοι clients. Επιστρέφει όλα τα bytes,
  ακόμη και NUL ή τη λέξη quit. Χειρίζεται partial sends και επανασυνδέσεις.
tcp_echo_server/src/network_config.h:
  Οι διευθύνσεις και η θύρα. Αλλαγή αυτού του αρχείου απαιτεί νέο build.
tcp_echo_server/src/eclypse_phy.c:
  Τοπικό αντίγραφο του AMD 2023.1 PHY module, με διατήρηση άδειας χρήσης.
  Η Realtek αρχικοποίηση διατηρεί ένα ήδη διαπραγματευμένο link και δίνει
  έως 30 δευτερόλεπτα στην αρχική διαπραγμάτευση. Το application object
  επιλύει τα PHY symbols πριν από το liblwip4.a, χωρίς αλλαγή στο SDK.

Δοκιμή από PowerShell
--------------------
Άνοιξε PowerShell στον φάκελο echo_tools και εκτέλεσε:

  .\echo_client.cmd 10.10.10.110 --message "Hello Eclypse Z7!"

Εκτενέστερος έλεγχος με binary δεδομένα και επανασυνδέσεις:

  .\echo_client.cmd 10.10.10.110 --test

Αποστολή αρχείου και σύγκριση των bytes που επιστρέφουν:

  .\echo_client.cmd 10.10.10.110 --file "C:\path\sample.bin"

Ο client χρησιμοποιεί την Python που περιλαμβάνεται στο Vitis· δεν χρειάζεται
εγκατάσταση επιπλέον πακέτων. Το TCP μεταφέρει byte stream, οπότε ο client
συγκεντρώνει τις μερικές λήψεις μέχρι να επιστραφούν όλα τα αναμενόμενα bytes.
Οι χρόνοι που τυπώνει είναι χρόνοι ελέγχου echo, όχι καθαρή μέτρηση throughput.

Build και επανεκκίνηση μετά από αλλαγή κώδικα
-------------------------------------------
  .\build_echo.cmd
  .\run_board.cmd

Το build_echo κάνει build του FreeRTOS BSP και της εφαρμογής.
Το run_board φορτώνει το υπάρχον Vivado bitstream και το ELF μέσω JTAG.
Δεν γράφει flash ή SD. Με διακοπή τροφοδοσίας χάνεται αυτή η φόρτωση και
πρέπει να εκτελεστεί ξανά το run_board. Τα projects παραμένουν στον δίσκο.
Το script στοχεύει μόνο το Eclypse με το παραπάνω JTAG serial.

Το run_board.cmd ξεκινά τον τοπικό hw_server, αν δεν εκτελείται ήδη.
Αν αναφέρει αποτυχία σύνδεσης, έλεγξε ότι ο hw_server της έκδοσης 2023.1
είναι διαθέσιμος στη θύρα 3121. Δεν αλλάζει ρυθμίσεις δικτύου των Windows.

Αλλαγή διευθύνσεων (μόνο εφόσον απαιτείται)
-----------------------------------------
  .\configure_network.cmd --board-ip 10.10.10.110 --netmask 255.255.255.0 --pc-ip 10.10.10.101 --mac 02:00:00:00:00:6e
  .\build_echo.cmd
  .\run_board.cmd

Μην χρησιμοποιήσεις την IP διαχείρισης του switch ως gateway, εκτός αν όντως
είναι και router για αυτό το subnet. PC και board πρέπει να είναι στο ίδιο VLAN.

Έλεγχος στο UART
---------------
Άνοιξε COM7 / 115200 / 8N1 πριν από το run_board, για να δεις όλη την εκκίνηση.
Μόνο ένα πρόγραμμα μπορεί να έχει ανοιχτή τη COM7 κάθε φορά.
Αναμενόμενα μηνύματα:
  Board IP: 10.10.10.110
  link speed for phy address ...
  READY: TCP echo server listening on 10.10.10.110:7

Το Waiting for Ethernet link αφορά το φυσικό Ethernet link και όχι την IP.
Ping επιβεβαιώνει IP επικοινωνία· μόνο το echo_client επιβεβαιώνει το TCP echo.

Περιορισμοί
-----------
Μέχρι 4 ενεργές TCP συνδέσεις. Ένας client που μένει συνδεδεμένος κρατά μία
θέση μέχρι να κλείσει τη σύνδεσή του. Δεν υπάρχει κρυπτογράφηση ή authentication.
Αυτή η εφαρμογή ελέγχει Ethernet/TCP επικοινωνία στον ARM του Zynq. Δεν
υλοποιεί ακόμη διαμόρφωση, αποδιαμόρφωση, RF μετάδοση ή μέτρηση BER καναλιού.

Τα test_echo_client.py ελέγχουν τον PC client με τοπικό test server, όχι το board.
Τα αποτελέσματα της πραγματικής δοκιμής στο board καταγράφονται χωριστά.
