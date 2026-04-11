#!/usr/bin/env perl
use strict;
use warnings;

my $in_create = 0;
my @create_lines;

sub normalize_line {
    my ($line) = @_;

    $line =~ s/\bAUTO_INCREMENT\b//g;
    $line =~ s/\bCHARACTER SET\s+\w+\b//gi;
    $line =~ s/\bCOLLATE\s+\w+\b//gi;
    $line =~ s/\bunsigned\b//gi;
    $line =~ s/\bzerofill\b//gi;
    $line =~ s/\benum\s*\((?:[^()]++|(?0))*\)/text/gi;
    $line =~ s/\bset\s*\((?:[^()]++|(?0))*\)/text/gi;
    $line =~ s/\s+DEFAULT_GENERATED\b//gi;
    $line =~ s/\s+ON UPDATE CURRENT_TIMESTAMP(?:\(\d+\))?\b//gi;
    $line =~ s/\s+CURRENT_TIMESTAMP\(\d+\)/ CURRENT_TIMESTAMP/gi;
    $line =~ s/\\'/'']/g;
    $line =~ s/\s+,\s+/, /g;
    $line =~ s/\(\s+/(/g;
    $line =~ s/\s+\)/)/g;
    $line =~ s/\s{2,}/ /g;
    $line =~ s/\s+,/,/g;
    $line =~ s/\s+$/\n/;

    return $line;
}

sub flush_create_table {
    my @kept;

    for my $line (@create_lines) {
        if ($line =~ /^\)\s*ENGINE=/i) {
            push @kept, ");\n";
            next;
        }

        next if $line =~ /^\s*(?:KEY|UNIQUE KEY|FULLTEXT KEY|SPATIAL KEY)\b/i;

        $line = normalize_line($line);
        push @kept, $line;
    }

    for (my $i = $#kept - 1; $i >= 0; $i--) {
        next if $kept[$i] =~ /^\s*$/;
        $kept[$i] =~ s/,\s*\n$/\n/;
        last;
    }

    print $_ for @kept;
    @create_lines = ();
}

while (my $line = <STDIN>) {
    next if $line =~ /^--/;
    next if $line =~ m{^/\*!.*\*/;\s*$};
    next if $line =~ /^\s*LOCK TABLES\b/i;
    next if $line =~ /^\s*UNLOCK TABLES\b/i;

    if ($in_create) {
        push @create_lines, $line;
        if ($line =~ /^\)\s*ENGINE=/i) {
            flush_create_table();
            $in_create = 0;
        }
        next;
    }

    if ($line =~ /^CREATE TABLE\b/i) {
        $in_create = 1;
        @create_lines = ($line);
        next;
    }

    next if $line =~ /^\s*$/;

    $line = normalize_line($line);
    print $line;
}
