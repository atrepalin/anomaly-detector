.PHONY: tag
	
ifeq ($(OS),Windows_NT)
    LAST_TAG := $(shell git describe --tags --abbrev=0 2>NUL || echo v0.0.0)
    NEW_TAG := $(shell echo $(LAST_TAG) | awk -F. -v OFS="." "{$$NF+=1; print}")
else
    LAST_TAG := $(shell git describe --tags --abbrev=0 2>/dev/null || echo v0.0.0)
    NEW_TAG := $(shell echo $(LAST_TAG) | awk -F. -v OFS='.' '{$$NF+=1; print}')
endif

tag:
	@echo Last tag: $(LAST_TAG)
	@echo New tag : $(NEW_TAG)
	git tag $(NEW_TAG)
	git push origin $(NEW_TAG)