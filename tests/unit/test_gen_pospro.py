import pytest
from pathlib import Path
from unittest.mock import patch

from gen_pospro import parse_xuser_lines, generate_pospro_lines, write_pospro_file, XuserEntry


class TestParseXuserLines:
    def test_basic(self):
        result = parse_xuser_lines(["XUSER XNIVPP 1 ;\n"])
        assert result == [XuserEntry("XNIVPP", 1)]

    def test_lowercase(self):
        result = parse_xuser_lines(["xuser dtsat 3\n"])
        assert result[0].name == "DTSAT"
        assert result[0].index == 3

    def test_no_semicolon(self):
        result = parse_xuser_lines(["XUSER NCUVE 4\n"])
        assert result == [XuserEntry("NCUVE", 4)]

    def test_extra_spaces(self):
        result = parse_xuser_lines(["XUSER    TRICMAX    5  ;\n"])
        assert result == [XuserEntry("TRICMAX", 5)]

    def test_mixed_case_name_uppercased(self):
        result = parse_xuser_lines(["XUSER ppresbar 2 ;\n"])
        assert result[0].name == "PPRESBAR"

    def test_sorted_by_index(self):
        lines = ["XUSER C 3 ;\n", "XUSER A 1 ;\n", "XUSER B 2 ;\n"]
        result = parse_xuser_lines(lines)
        assert [e.index for e in result] == [1, 2, 3]
        assert [e.name for e in result] == ["A", "B", "C"]

    def test_ignores_non_xuser_lines(self):
        lines = ["* comment\n", "XUSER XNIVPP 1 ;\n", "SOME_VAR = 1.0 ;\n"]
        result = parse_xuser_lines(lines)
        assert len(result) == 1
        assert result[0].name == "XNIVPP"

    def test_empty_dat_exits(self):
        with pytest.raises(SystemExit):
            parse_xuser_lines(["* no xuser here\n", "VAR = 1.0 ;\n"])

    def test_no_lines_exits(self):
        with pytest.raises(SystemExit):
            parse_xuser_lines([])

    def test_duplicate_index_exits(self):
        lines = ["XUSER VARA 1 ;\n", "XUSER VARB 1 ;\n"]
        with pytest.raises(SystemExit):
            parse_xuser_lines(lines)

    def test_duplicate_name_exits(self):
        lines = ["XUSER VARA 1 ;\n", "XUSER VARA 2 ;\n"]
        with pytest.raises(SystemExit):
            parse_xuser_lines(lines)

    def test_multiple_valid_entries(self):
        lines = [
            "XUSER XNIVPP 1 ;\n",
            "XUSER PPRESBAR 2 ;\n",
            "xuser dtsat 3 ;\n",
        ]
        result = parse_xuser_lines(lines)
        assert len(result) == 3
        assert result[0] == XuserEntry("DTSAT", 3) or result[0] == XuserEntry("XNIVPP", 1)


class TestGeneratePosproLines:
    def test_single_entry_format(self):
        entries = [XuserEntry("XNIVPP", 1)]
        result = generate_pospro_lines(entries)
        assert result == ["XNIVPP = CHRONO XUSER 1 ;"]

    def test_multiple_entries(self):
        entries = [XuserEntry("XNIVPP", 1), XuserEntry("PPRESBAR", 2)]
        result = generate_pospro_lines(entries)
        assert result[0] == "XNIVPP = CHRONO XUSER 1 ;"
        assert result[1] == "PPRESBAR = CHRONO XUSER 2 ;"

    def test_preserves_order(self):
        entries = [XuserEntry("A", 1), XuserEntry("B", 2), XuserEntry("C", 3)]
        result = generate_pospro_lines(entries)
        assert len(result) == 3
        assert result[0].startswith("A")
        assert result[1].startswith("B")
        assert result[2].startswith("C")

    def test_format_exact(self):
        entries = [XuserEntry("NCUVE", 4)]
        result = generate_pospro_lines(entries)
        assert result[0] == "NCUVE = CHRONO XUSER 4 ;"

    def test_empty_entries(self):
        result = generate_pospro_lines([])
        assert result == []


class TestWritePosproFile:
    def test_creates_file(self, tmp_path):
        output = tmp_path / "pospro_calcul.dat"
        write_pospro_file(output, ["A = CHRONO XUSER 1 ;"], "HEADER\n", "FOOTER\n")
        assert output.exists()

    def test_header_at_top(self, tmp_path):
        output = tmp_path / "pospro_calcul.dat"
        write_pospro_file(output, ["A = CHRONO XUSER 1 ;"], "MY_HEADER\n", "FOOTER\n")
        content = output.read_text(encoding="utf-8")
        assert content.startswith("MY_HEADER")

    def test_footer_at_end(self, tmp_path):
        output = tmp_path / "pospro_calcul.dat"
        write_pospro_file(output, ["A = CHRONO XUSER 1 ;"], "HEADER\n", "MY_FOOTER\n")
        content = output.read_text(encoding="utf-8")
        assert content.endswith("MY_FOOTER\n")

    def test_lines_between_header_and_footer(self, tmp_path):
        output = tmp_path / "pospro_calcul.dat"
        lines = ["A = CHRONO XUSER 1 ;", "B = CHRONO XUSER 2 ;"]
        write_pospro_file(output, lines, "H\n", "F\n")
        content = output.read_text(encoding="utf-8")
        assert "A = CHRONO XUSER 1 ;" in content
        assert "B = CHRONO XUSER 2 ;" in content

    def test_each_line_on_own_row(self, tmp_path):
        output = tmp_path / "pospro_calcul.dat"
        lines = ["A = CHRONO XUSER 1 ;", "B = CHRONO XUSER 2 ;"]
        write_pospro_file(output, lines, "H\n", "F\n")
        content_lines = output.read_text(encoding="utf-8").splitlines()
        xuser_lines = [l for l in content_lines if "CHRONO XUSER" in l]
        assert len(xuser_lines) == 2

    def test_empty_lines(self, tmp_path):
        output = tmp_path / "pospro_calcul.dat"
        write_pospro_file(output, [], "H\n", "F\n")
        content = output.read_text(encoding="utf-8")
        assert content == "H\nF\n"
